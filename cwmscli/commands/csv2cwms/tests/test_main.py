import importlib
import os
import tempfile
from datetime import datetime

import pytest


def test_load_timeseries_missing_column_aborts(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")

    file_data = {
        "header": ["Time", "Headwater", "Tailwater"],
        "data": {
            1742938200: ["03/25/2025 20:30:00", "599.95", "405.54"],
            1742939100: ["03/25/2025 20:45:00", "599.92", "405.53"],
        },
    }
    config = {
        "interval": 900,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Bad.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater+MissingColumn",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    with pytest.raises(ValueError) as excinfo:
        csv2_main.load_timeseries(file_data, "BROK", config)

    message = str(excinfo.value)
    assert "Configured CSV columns were not found in the input file" in message
    assert "Skipping BROK" in message
    assert "Headwater+MissingColumn" in message
    assert "MissingColumn" in message
    assert "Available CSV columns: Time, Headwater, Tailwater" in message
    assert "csv2cwms_complete_config.html" in message


def test_load_timeseries_rounds_to_nearest_interval(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp()): [
                "2025-03-25 12:07",
                "10.0",
            ],
            int(datetime(2025, 3, 25, 12, 52, tzinfo=tz).timestamp()): [
                "2025-03-25 12:52",
                "20.0",
            ],
        },
        "source_timezone": tz,
    }
    config = {
        "round_to_nearest": True,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [
        [int(datetime(2025, 3, 25, 12, 0, tzinfo=tz).timestamp()) * 1000, 10.0, 3],
        [int(datetime(2025, 3, 25, 13, 0, tzinfo=tz).timestamp()) * 1000, 20.0, 3],
    ]


def test_load_timeseries_uses_raw_timestamps_when_rounding_disabled(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")
    first_epoch = int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp())
    second_epoch = int(datetime(2025, 3, 25, 12, 24, tzinfo=tz).timestamp())

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            first_epoch: ["2025-03-25 12:07", "10.0"],
            second_epoch: ["2025-03-25 12:24", "20.0"],
        },
        "source_timezone": tz,
    }
    config = {
        "interval": second_epoch - first_epoch,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [
        [first_epoch * 1000, 10.0, 3],
        [second_epoch * 1000, 20.0, 3],
    ]


def test_load_timeseries_uses_raw_timestamps_for_zero_interval(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")
    rows = [
        (datetime(2026, 8, 31, 15, 40, tzinfo=tz), "24.67"),
        (datetime(2026, 9, 1, 13, 36, tzinfo=tz), "24.57"),
        (datetime(2026, 9, 1, 13, 50, tzinfo=tz), "24.67"),
        (datetime(2026, 9, 1, 16, 47, tzinfo=tz), "24.87"),
    ]
    file_data = {
        "header": ["TIMESTAMP", "VALUE"],
        "data": {
            int(ts.timestamp()): [ts.strftime("%m/%d/%Y %H:%M"), value]
            for ts, value in rows
        },
        "source_timezone": tz,
    }
    config = {
        "interval": 0,
        "input_files": {
            "C43-S470": {
                "timeseries": {
                    "C43-S470.Elev-Tail.Inst.0.0.SFWMD-DWR": {
                        "columns": "VALUE",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "C43-S470", config)

    assert result[0]["values"] == [
        [int(ts.timestamp()) * 1000, float(value), 3] for ts, value in rows
    ]


def test_config_check_accepts_explicit_zero_interval(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    config = {
        "interval": 0,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                    }
                }
            }
        },
    }
    messages = []
    monkeypatch.setattr(
        csv2_main.logger, "warning", lambda msg, *a, **k: messages.append(str(msg))
    )

    csv2_main.config_check(config)

    assert not any("interval" in msg for msg in messages)


def test_load_timeseries_preserves_raw_value_when_precision_omitted(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")
    epoch = int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp())

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            epoch: ["2025-03-25 12:07", "10.12345"],
        },
        "source_timezone": tz,
    }
    config = {
        "interval": 900,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [[epoch * 1000, 10.12345, 3]]


def test_load_timeseries_rounds_to_configured_interval_when_present(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp()): [
                "2025-03-25 12:07",
                "10.0",
            ],
            int(datetime(2025, 3, 25, 12, 24, tzinfo=tz).timestamp()): [
                "2025-03-25 12:24",
                "20.0",
            ],
        },
        "source_timezone": tz,
    }
    config = {
        "interval": 1800,
        "round_to_nearest": True,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [
        [int(datetime(2025, 3, 25, 12, 0, tzinfo=tz).timestamp()) * 1000, 10.0, 3],
        [int(datetime(2025, 3, 25, 12, 30, tzinfo=tz).timestamp()) * 1000, 20.0, 3],
    ]


def test_load_timeseries_uses_last_value_when_multiple_found(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")
    rounded_epoch = int(datetime(2025, 3, 25, 12, 0, tzinfo=tz).timestamp())

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp()): [
                "2025-03-25 12:07",
                "10.0",
            ],
            int(datetime(2025, 3, 25, 12, 24, tzinfo=tz).timestamp()): [
                "2025-03-25 12:24",
                "20.0",
            ],
        },
        "source_timezone": tz,
    }
    config = {
        "round_to_nearest": True,
        "use_if_multiple": "last",
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [[rounded_epoch * 1000, 20.0, 3]]


def test_load_timeseries_averages_multiple_values_when_configured(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")
    rounded_epoch = int(datetime(2025, 3, 25, 12, 0, tzinfo=tz).timestamp())

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp()): [
                "2025-03-25 12:07",
                "10.0",
            ],
            int(datetime(2025, 3, 25, 12, 24, tzinfo=tz).timestamp()): [
                "2025-03-25 12:24",
                "20.0",
            ],
        },
        "source_timezone": tz,
    }
    config = {
        "round_to_nearest": True,
        "use_if_multiple": "average",
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    result = csv2_main.load_timeseries(file_data, "BROK", config)

    assert result[0]["values"] == [[rounded_epoch * 1000, 15.0, 3]]


def test_load_timeseries_errors_on_multiple_values_when_configured(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    tz = csv2_main.safe_zoneinfo("UTC")

    file_data = {
        "header": ["Time", "Headwater"],
        "data": {
            int(datetime(2025, 3, 25, 12, 7, tzinfo=tz).timestamp()): [
                "2025-03-25 12:07",
                "10.0",
            ],
            int(datetime(2025, 3, 25, 12, 24, tzinfo=tz).timestamp()): [
                "2025-03-25 12:24",
                "20.0",
            ],
        },
        "source_timezone": tz,
    }
    config = {
        "round_to_nearest": True,
        "use_if_multiple": "error",
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.1Hour.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "units": "ft",
                        "precision": 2,
                    }
                }
            }
        },
    }

    with pytest.raises(ValueError) as excinfo:
        csv2_main.load_timeseries(file_data, "BROK", config)

    assert "Multiple values found for timeseries" in str(excinfo.value)


def test_parse_file_uses_date_col_when_configured(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, encoding="utf-8"
    ) as handle:
        handle.write("Headwater,ObservedAt,Tailwater\n")
        handle.write("10.0,2025-03-25 12:07,8.0\n")
        file_path = handle.name

    try:
        result = csv2_main.parse_file(
            file_path,
            None,
            "%Y-%m-%d %H:%M",
            "UTC",
            {"date_col": "ObservedAt"},
        )
    finally:
        os.remove(file_path)

    expected_epoch = int(
        datetime(2025, 3, 25, 12, 7, tzinfo=csv2_main.safe_zoneinfo("UTC")).timestamp()
    )
    assert result["header"] == ["Headwater", "ObservedAt", "Tailwater"]
    assert result["data"][expected_epoch] == [["10.0", "2025-03-25 12:07", "8.0"]]


def test_parse_file_suggests_date_col_when_first_column_is_not_a_date(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, encoding="utf-8"
    ) as handle:
        handle.write("Headwater,ObservedAt\n")
        handle.write("not-a-date,2025-03-25 12:07\n")
        file_path = handle.name

    try:
        with pytest.raises(ValueError) as excinfo:
            csv2_main.parse_file(file_path, None, "%Y-%m-%d %H:%M", "UTC")
    finally:
        os.remove(file_path)

    message = str(excinfo.value)
    assert "Unable to parse a timestamp from the first CSV column" in message
    assert "date_col" in message
    assert "Headwater" in message
    assert "csv2cwms_complete_config.html" in message


def test_parse_file_ignores_hash_rows(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".csv", delete=False, encoding="utf-8"
    ) as handle:
        handle.write("# comment header line\n")
        handle.write("Time,Headwater\n")
        handle.write("# 2025-03-25 12:00,999.0\n")
        handle.write("2025-03-25 12:07,10.0\n")
        file_path = handle.name

    try:
        result = csv2_main.parse_file(
            file_path,
            None,
            "%Y-%m-%d %H:%M",
            "UTC",
        )
    finally:
        os.remove(file_path)

    expected_epoch = int(
        datetime(2025, 3, 25, 12, 7, tzinfo=csv2_main.safe_zoneinfo("UTC")).timestamp()
    )
    assert result["header"] == ["Time", "Headwater"]
    assert result["data"][expected_epoch] == [["2025-03-25 12:07", "10.0"]]


def test_config_check_rejects_invalid_top_level_keys(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    config = {
        "interval": 900,
        "bogus": True,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                    }
                }
            }
        },
    }

    with pytest.raises(ValueError) as excinfo:
        csv2_main.config_check(config)

    message = str(excinfo.value)
    assert "Invalid configuration key(s)" in message
    assert "bogus" in message
    assert "csv2cwms_complete_config.html" in message


def test_config_check_rejects_invalid_file_level_keys(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    config = {
        "interval": 900,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                    }
                },
                "unexpected_file_key": "x",
            }
        },
    }

    with pytest.raises(ValueError) as excinfo:
        csv2_main.config_check(config)

    message = str(excinfo.value)
    assert "Invalid configuration key(s)" in message
    assert "unexpected_file_key" in message
    assert "BROK" in message
    assert "csv2cwms_complete_config.html" in message


def test_config_check_rejects_invalid_timeseries_keys(monkeypatch):
    monkeypatch.setenv("CDA_API_KEY", "test-key")
    monkeypatch.setenv("CDA_OFFICE", "SWT")
    monkeypatch.setenv("CDA_HOST", "https://example.test")

    csv2_main = importlib.import_module("cwmscli.commands.csv2cwms.__main__")
    config = {
        "interval": 900,
        "input_files": {
            "BROK": {
                "timeseries": {
                    "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda": {
                        "columns": "Headwater",
                        "bad_ts_key": True,
                    }
                }
            }
        },
    }

    with pytest.raises(ValueError) as excinfo:
        csv2_main.config_check(config)

    message = str(excinfo.value)
    assert "Invalid configuration key(s)" in message
    assert "bad_ts_key" in message
    assert "BROK.Elev.Inst.15Minutes.0.Rev-SCADA-cda" in message
    assert "csv2cwms_complete_config.html" in message
