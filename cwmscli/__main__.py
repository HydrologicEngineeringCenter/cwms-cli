import logging
import os
import sys
from typing import Optional

import click
from click.core import ParameterSource

from cwmscli.commands import commands_cwms
from cwmscli.commands.env import env_group
from cwmscli.dss import dss_group
from cwmscli.load import __main__ as load
from cwmscli.nws import nws_group
from cwmscli.usgs import usgs_group
from cwmscli.utils.click_help import add_version_to_help_tree
from cwmscli.utils.friendly_errors import (
    cda_stack_trace,
    format_cda_stack_trace,
    to_user_facing_error,
)
from cwmscli.utils.links import BUG_REPORT_URL
from cwmscli.utils.logging import (
    LoggingConfig,
    apply_logging_policies,
    current_environment,
    setup_logging,
)
from cwmscli.utils.ssl_errors import is_cert_verify_error, ssl_help_text
from cwmscli.utils.version_cli import show_version_and_exit


@click.group(context_settings=dict(help_option_names=["-h", "--help"]))
@click.option(
    "--version",
    "-V",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=show_version_and_exit,
    help="Show the cwms-cli version and exit.",
)
@click.option(
    "--log-file",
    type=click.Path(dir_okay=False, writable=True, resolve_path=True),
    default=None,
    help="Write logs to a file. If set, disables color completely.",
)
@click.option(
    "--no-color",
    is_flag=True,
    default=False,
    help="Disable colored output in the terminal.",
)
@click.option(
    "--log-level",
    type=click.Choice(
        ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], case_sensitive=False
    ),
    default="INFO",
)
@click.option(
    "-q",
    "--quiet",
    is_flag=True,
    default=False,
    help="Suppress routine output; warnings and errors still print.",
)
@click.option(
    "--non-interactive/--interactive",
    default=None,
    envvar="CWMS_CLI_NON_INTERACTIVE",
    help=(
        "Disable prompts. Automatically enabled when standard input is not a "
        "terminal or a CI environment is detected."
    ),
)
@click.pass_context
def cli(
    ctx: click.Context,
    log_file: Optional[str],
    no_color: bool,
    log_level: str,
    quiet: bool,
    non_interactive: Optional[bool],
) -> None:
    level = getattr(logging, log_level.upper(), logging.INFO)
    level = apply_logging_policies(
        level,
        quiet=quiet,
        environment=current_environment(),
        explicit_log_level=ctx.get_parameter_source("log_level")
        == ParameterSource.COMMANDLINE,
    )

    # Disable colors if stdout isn't a TTY (piped/redirected)
    tty = sys.stdout.isatty()
    color = (not no_color) and ("NO_COLOR" not in os.environ) and tty
    setup_logging(LoggingConfig(level=level, log_file=log_file, color=color))


cli.add_command(usgs_group, name="usgs")
cli.add_command(nws_group, name="nws")
cli.add_command(commands_cwms.shef_group)
cli.add_command(commands_cwms.csv2cwms_cmd)
cli.add_command(commands_cwms.login_cmd)
cli.add_command(commands_cwms.update_cli_cmd)
cli.add_command(commands_cwms.blob_group)
cli.add_command(commands_cwms.clob_group)
cli.add_command(commands_cwms.ldm_group)
cli.add_command(commands_cwms.users_group)
cli.add_command(env_group)
cli.add_command(load.load_group)
cli.add_command(dss_group)
add_version_to_help_tree(cli)


def main() -> None:
    """
    Entrypoint wrapper so we can print friendly guidance without a traceback
    for known TLS/cert issues.
    """
    debug = os.getenv("CWMS_CLI_DEBUG", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    try:
        if len(sys.argv) == 1:
            cli.main(args=["--help"], prog_name="cwms-cli", standalone_mode=False)
            raise SystemExit(0)
        cli(standalone_mode=False)
    except SystemExit:
        raise
    except click.ClickException as e:
        debug = debug or logging.getLogger().isEnabledFor(logging.DEBUG)
        if debug:
            server_stack_trace = cda_stack_trace(e)
            if server_stack_trace is not None:
                click.echo(format_cda_stack_trace(server_stack_trace), err=True)
                raise SystemExit(e.exit_code)
        else:
            if is_cert_verify_error(e):
                click.echo(ssl_help_text(), err=True)
                raise SystemExit(2)
            friendly_error = to_user_facing_error(e)
            if friendly_error is not None:
                logging.debug("Suppressed traceback for CLI exception", exc_info=e)
                friendly_error.show()
                raise SystemExit(friendly_error.exit_code)
        e.show()
        raise SystemExit(e.exit_code)
    except Exception as e:
        # The environment switch supports failures before Click configures logging.
        # Once CLI setup has run, --log-level DEBUG enables the same behavior.
        debug = debug or logging.getLogger().isEnabledFor(logging.DEBUG)

        if is_cert_verify_error(e) and not debug:
            click.echo(ssl_help_text(), err=True)
            raise SystemExit(2)

        if debug:
            server_stack_trace = cda_stack_trace(e)
            if server_stack_trace is not None:
                click.echo(format_cda_stack_trace(server_stack_trace), err=True)
                raise SystemExit(1)
        else:
            friendly_error = to_user_facing_error(e)
            if friendly_error is not None:
                logging.debug("Suppressed traceback for CLI exception", exc_info=e)
                friendly_error.show()
                raise SystemExit(friendly_error.exit_code)

        click.echo(f"Unexpected error. Report it at {BUG_REPORT_URL}", err=True)
        # Preserve raw exception behavior when CDA did not provide a server stack
        # trace so an issue report includes useful diagnostic details.
        raise


if __name__ == "__main__":
    main()
