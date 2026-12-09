# Export and import formats

## Choosing

| Data | Format |
| --- | --- |
| Small tables people open in a spreadsheet (under ~1 M rows) | CSV with metadata header |
| A stream from a device or between your own tools | Binary with a versioned header |
| Large multi-dimensional arrays, several channels and rates | HDF5 |
| Large tables queried by column, analysed in pandas, DuckDB, Spark | Parquet |

Spreadsheets stop at 1,048,576 rows: a longer CSV is silently truncated when opened.

## CSV

- First lines are metadata, each prefixed (`# key: value`): format version, source identity,
  software version, start time in ISO 8601 with offset, nominal and measured sample rate,
  calibration applied, completeness (expected, received, gaps).
- Then one header row; units in the column name (`time_s`, `accel_x_g`, `temp_degC`).
- UTF-8, dot decimal separator, comma field separator, `\n` line ends, no thousands separator,
  no localisation of numbers, dates or headers. Enough digits to round-trip (`repr` of a float,
  or a fixed precision justified by the sensor resolution).
- Write raw counts in their own columns when the conversion may change.
- One file per run and source; a completeness report beside the data files.

## Binary

- Header: magic (4 bytes), format version, header length, endianness stated (little-endian
  by default), then fields; readers skip unknown header bytes using the length.
- Records: fixed layout or type-length-value; each record or block carries sequence and CRC.
- The format is specified in a document with literal example bytes; the reader is tested on
  those bytes, and against truncated and wrong-version files.

## HDF5

- One dataset per channel (or one 2-D dataset per rate group), attributes for units, rate,
  start time and calibration.
- Chunking is required for compression and for extendable datasets; match the chunk shape to
  the usual read (a time window), not too small (lookup overhead) nor too large (whole
  chunks decompress for a small read).
- Write by appending chunks; close the file to flush. A crash during write can leave the file
  unreadable: write a new file and rename it when complete.

## Parquet

- Columnar, typed, compressed, with min/max statistics per row group so readers skip groups.
- Row groups: larger favours full scans, smaller favours selective reads and lowers writer
  memory; engines default to around 128 MB or ~100 k rows. Pick and state it.
- Store timestamps as a timestamp type with unit and UTC flag, not as strings.
- Put recording metadata in the file's key-value metadata.

## Writing safely

- Write to `name.tmp` in the target folder, flush and fsync, then rename over `name`
  (`os.replace`): atomic on one volume, so a reader sees the old or the new file.
- Never write the export into the folder a watcher imports from without that rename.

## Import

- Idempotent: identify each record by (source, sequence) or a session by a stable key (name
  plus creation time); a second import adds nothing and merges only what is new.
- Import into a scratch copy, validate, then commit; a refused file leaves the target
  unchanged and says why.
- From a watched folder, take a file only when its size has been stable over a full check
  interval, or when it appears by rename.
- Refuse foreign or newer-version files with a clear message.

## Round trip and checks

- Export then import a golden recording, compare every value and every metadata field.
- Verify an export with an independent reader written from the format specification (or a
  standard tool: `h5dump`, a Parquet reader), not with the exporter's own decoder.
- Ranges chosen in a UI are inclusive at the resolution stored: hidden seconds or
  milliseconds left in a picker silently drop records.

## Sources

- https://docs.hdfgroup.org/archive/support/HDF5/doc/Advanced/Chunking/index.html
- https://parquet.apache.org/docs/file-format/configurations/
- https://duckdb.org/docs/current/data/parquet/tips
- https://www.rfc-editor.org/rfc/rfc4180 (CSV)
- https://www.rfc-editor.org/rfc/rfc3339 (timestamps in ISO 8601 form)
- https://docs.python.org/3/library/os.html#os.replace
- https://support.microsoft.com/office/excel-specifications-and-limits-1672b34d-7043-467e-8e27-269d656771c3
