# Spotify Data Analysis

This project converts Spotify's **Extended Streaming History** JSON export into CSV files and analyzes the listening history in a Jupyter notebook. It produces separate yearly Audio and Video files, plus combined files, and uses the Audio history for the Wrapped-style analysis.

## Project layout

- `data_json/Spotify Extended Streaming History/` — source JSON files downloaded from Spotify.
- `data_change.py` — combines the JSON chunks and writes yearly and all-years CSV files.
- `data_csv/` — generated CSV files.
- `main.ipynb` — yearly and all-time analysis of the Audio history.

## Prepare the CSV files

Place the Extended Streaming History JSON files in the folder above, then run this from the project directory:

```bash
python data_change.py
```

The script groups records by the year in each record's `ts` timestamp, so a record is filed by its actual date even if it is in a JSON chunk named for a neighboring year. It combines chunks of the same type and year, and writes:

- `data_csv/Streaming_History_Audio_<year>.csv`
- `data_csv/Streaming_History_Video_<year>.csv`
- `data_csv/Streaming_History_Audio_All.csv`
- `data_csv/Streaming_History_Video_All.csv`

The combined files contain the same columns as the source records. Running the script again refreshes these generated CSV files.

## Run the analysis

Open `main.ipynb` and run the notebook from top to bottom after generating the CSV files. The notebook reads `Streaming_History_Audio_All.csv`, separates the data by year, and also analyzes the full history together.

For each year in the export, and again for all years combined, the analysis includes:

- Listening time, track and artist variety, active days, and average daily listening.
- Top tracks, artists, and albums, ranked by qualified plays.
- Charts and a monthly table for listening by month, weekday, and hour (UTC).
- Highlights such as the top month, weekday, and listening hour, plus shuffle, skip, and playback-start patterns.
- A country table showing stream-event counts and each country's share of the report.

The country table uses Spotify's `conn_country` value and counts each history row as one stream event, including rows without a track name. Missing country values are shown as `Unknown`. Track rankings and listening-time summaries exclude rows without a track name.

## How plays and listening time are counted

- A **qualified play** is a recorded track event with at least 30,000 milliseconds played.
- Listening-time totals include all recorded time for named tracks, including listens shorter than 30 seconds.
- Country counts use all history rows, not only qualified plays.
- These are analyses of the supplied export and are not official Spotify Wrapped results.

The notebook uses `pandas` and `matplotlib`; the CSV conversion script uses only the Python standard library.
