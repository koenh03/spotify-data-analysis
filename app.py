from pathlib import Path
from flask import Flask, jsonify, render_template, request
import pandas as pd

app = Flask(__name__)

DATA_FILE = Path("spotify_data_csv") / "Streaming_History_Audio_All.csv"
TIMEZONE = "UTC"  # Change to e.g. "Europe/Amsterdam" for local dates/hours
WEEKDAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def load_spotify_data():
    if not DATA_FILE.is_file():
        raise FileNotFoundError(
            f"Could not find {DATA_FILE.resolve()}. "
            "Make sure you run app.py from the same folder as main.ipynb."
        )

    columns = [
        "ts",
        "ms_played",
        "master_metadata_track_name",
        "master_metadata_album_artist_name",
        "master_metadata_album_album_name",
        "reason_start",
        "shuffle",
        "skipped",
        "conn_country",
    ]
    df = pd.read_csv(DATA_FILE, usecols=columns, low_memory=False)
    df["ts"] = pd.to_datetime(df["ts"], utc=True, format="ISO8601", errors="raise")
    if TIMEZONE != "UTC":
        df["ts"] = df["ts"].dt.tz_convert(TIMEZONE)

    df["ms_played"] = pd.to_numeric(df["ms_played"], errors="raise").fillna(0)
    df["year"] = df["ts"].dt.year.astype(int)
    df["conn_country_clean"] = df["conn_country"].fillna("Unknown").replace("", "Unknown")

    # Named track records (matches main.ipynb filtering)
    tracks = df.loc[df["master_metadata_track_name"].notna()].copy()
    tracks["track"] = tracks["master_metadata_track_name"]
    tracks["artist"] = tracks["master_metadata_album_artist_name"].fillna("Unknown artist")
    tracks["album"] = tracks["master_metadata_album_album_name"].fillna("Unknown album")
    tracks["qualified_play"] = tracks["ms_played"] >= 30_000
    tracks["skipped_flag"] = tracks["skipped"].astype(str).str.lower().eq("true")
    tracks["shuffle_flag"] = tracks["shuffle"].astype(str).str.lower().eq("true")
    tracks["date"] = tracks["ts"].dt.date
    tracks["hour"] = tracks["ts"].dt.hour.astype(int)
    tracks["weekday_num"] = tracks["ts"].dt.dayofweek.astype(int)
    tracks["weekday_name"] = tracks["weekday_num"].map(lambda d: WEEKDAY_ORDER[d])
    tracks["month_num"] = tracks["ts"].dt.month.astype(int)

    # Precompute the very first year each artist was ever played for Discovery analysis
    first_artist_year = tracks.groupby("artist")["year"].min().rename("first_year")
    tracks = tracks.merge(first_artist_year, on="artist", how="left")

    years = sorted(int(y) for y in tracks["year"].unique())
    return df, tracks, years


ALL_EVENTS, ALL_TRACKS, AVAILABLE_YEARS = load_spotify_data()
EARLIEST_YEAR = AVAILABLE_YEARS[0] if AVAILABLE_YEARS else None


def compute_longest_streak(dates_series: pd.Series) -> int:
    """Calculates longest consecutive daily streak of active listening."""
    if dates_series.empty:
        return 0
    unique_dates = pd.Series(sorted(dates_series.unique()))
    diffs = pd.to_datetime(unique_dates).diff().dt.days
    streak_groups = (diffs != 1).cumsum()
    return int(unique_dates.groupby(streak_groups).size().max())


def build_period_report(label: str, history_rows: pd.DataFrame, track_rows: pd.DataFrame, year_int=None):
    if track_rows.empty:
        return {"error": f"No named track records found for {label}."}

    total_ms = float(track_rows["ms_played"].sum())
    total_minutes = total_ms / 60_000
    total_hours = total_ms / 3_600_000
    qualified_plays = int(track_rows["qualified_play"].sum())
    distinct_tracks = int(track_rows["track"].nunique())
    distinct_artists = int(track_rows["artist"].nunique())
    distinct_albums = int(track_rows["album"].nunique())

    calendar_days = int((track_rows["ts"].max().normalize() - track_rows["ts"].min().normalize()).days + 1)
    active_rows = track_rows.loc[track_rows["ms_played"] > 0]
    active_days = int(active_rows["date"].nunique())
    longest_streak = compute_longest_streak(active_rows["date"])

    # Peak single listening day
    daily_hours = track_rows.groupby("date")["ms_played"].sum() / 3_600_000
    peak_date = str(daily_hours.idxmax())
    peak_day_hours = round(float(daily_hours.max()), 2)

    # Shuffle & Skip rates
    shuffle_rate = round(float(track_rows["shuffle_flag"].mean() * 100), 1)
    skip_rate = round(float(track_rows["skipped_flag"].mean() * 100), 1)

    # Discovery & Loyalty metrics
    if year_int is not None:
        new_artists_count = int(track_rows.loc[track_rows["first_year"] == year_int, "artist"].nunique())
    else:
        new_artists_count = distinct_artists

    # Top Tracks, Artists, Albums
    top_tracks_df = (
        track_rows.groupby(["track", "artist", "album"], dropna=False)
        .agg(
            qualified_plays=("qualified_play", "sum"),
            minutes_listened=("ms_played", lambda v: v.sum() / 60_000),
            skip_rate=("skipped_flag", lambda v: v.mean() * 100),
        )
        .sort_values(["qualified_plays", "minutes_listened"], ascending=False)
        .head(15)
        .reset_index()
    )

    artist_stats = (
        track_rows.groupby("artist")
        .agg(
            events=("track", "count"),
            qualified_plays=("qualified_play", "sum"),
            minutes_listened=("ms_played", lambda v: v.sum() / 60_000),
            distinct_tracks=("track", "nunique"),
            skip_rate=("skipped_flag", lambda v: v.mean() * 100),
        )
        .reset_index()
    )
    top_artists_df = artist_stats.sort_values(["qualified_plays", "minutes_listened"], ascending=False).head(15)

    top5_minutes = float(top_artists_df.head(5)["minutes_listened"].sum())
    top5_concentration = round((top5_minutes / total_minutes * 100), 1) if total_minutes > 0 else 0.0

    top_albums_df = (
        track_rows.groupby(["album", "artist"])
        .agg(
            qualified_plays=("qualified_play", "sum"),
            minutes_listened=("ms_played", lambda v: v.sum() / 60_000),
        )
        .sort_values(["qualified_plays", "minutes_listened"], ascending=False)
        .head(10)
        .reset_index()
    )

    # Skip habit leaderboards (minimum 15 track events for statistical relevance)
    eligible_skip_artists = artist_stats.loc[artist_stats["events"] >= 15]
    most_skipped_df = eligible_skip_artists.sort_values(["skip_rate", "events"], ascending=[False, False]).head(5)
    least_skipped_df = eligible_skip_artists.sort_values(["skip_rate", "qualified_plays"], ascending=[True, False]).head(5)

    # Monthly series
    monthly_period = track_rows["ts"].dt.tz_localize(None).dt.to_period("M")
    monthly_df = (
        track_rows.groupby(monthly_period)
        .agg(
            hours=("ms_played", lambda v: v.sum() / 3_600_000),
            plays=("qualified_play", "sum"),
        )
        .sort_index()
    )
    top_month_period = monthly_df["hours"].idxmax()

    # Fixed 1..12 month breakdown (used for clean year-over-year chart comparisons)
    by_calendar_month = (
        track_rows.groupby("month_num")["ms_played"]
        .sum()
        .div(3_600_000)
        .reindex(range(1, 13), fill_value=0.0)
    )

    # Weekday series
    weekday_df = (
        track_rows.groupby("weekday_name")
        .agg(
            hours=("ms_played", lambda v: v.sum() / 3_600_000),
            plays=("qualified_play", "sum"),
        )
        .reindex(WEEKDAY_ORDER, fill_value=0.0)
    )
    top_weekday = str(weekday_df["hours"].idxmax())

    # Hourly series (0..23)
    hourly_df = (
        track_rows.groupby("hour")
        .agg(
            hours=("ms_played", lambda v: v.sum() / 3_600_000),
            plays=("qualified_play", "sum"),
        )
        .reindex(range(24), fill_value=0.0)
    )
    top_hour = int(hourly_df["hours"].idxmax())

    # Time-of-Day Persona Buckets
    tod_Split = {
        "Late Night (00–05)": round(float(hourly_df.loc[0:5, "hours"].sum()), 1),
        "Morning (06–11)": round(float(hourly_df.loc[6:11, "hours"].sum()), 1),
        "Afternoon (12–17)": round(float(hourly_df.loc[12:17, "hours"].sum()), 1),
        "Evening (18–23)": round(float(hourly_df.loc[18:23, "hours"].sum()), 1),
    }
    top_persona = max(tod_Split, key=tod_Split.get)

    # Heatmap matrix: 7 weekdays x 24 hours
    heatmap_matrix = (
        track_rows.groupby(["weekday_num", "hour"])["ms_played"]
        .sum()
        .div(3_600_000)
        .unstack("hour")
        .reindex(index=range(7), columns=range(24), fill_value=0.0)
        .fillna(0.0)
        .round(2)
    )

    # Country breakdown & Playback start reasons
    country_counts = history_rows["conn_country_clean"].value_counts()
    countries = [
        {
            "country": str(code),
            "events": int(cnt),
            "share": round(float(cnt / len(history_rows) * 100), 1),
        }
        for code, cnt in country_counts.head(10).items()
    ]

    reasons = track_rows["reason_start"].fillna("Unknown").replace("", "Unknown").value_counts().head(6)
    reason_list = [
        {"reason": str(r), "events": int(c), "share": round(float(c / len(track_rows) * 100), 1)}
        for r, c in reasons.items()
    ]

    return {
        "label": label,
        "year": year_int,
        "is_baseline_year": year_int == EARLIEST_YEAR,
        "kpis": {
            "total_hours": round(total_hours, 1),
            "total_minutes": round(total_minutes, 0),
            "qualified_plays": qualified_plays,
            "distinct_tracks": distinct_tracks,
            "distinct_artists": distinct_artists,
            "distinct_albums": distinct_albums,
            "active_days": active_days,
            "calendar_days": calendar_days,
            "daily_avg_minutes": round(total_minutes / max(calendar_days, 1), 1),
            "longest_streak_days": longest_streak,
            "peak_date": peak_date,
            "peak_day_hours": peak_day_hours,
            "shuffle_rate": shuffle_rate,
            "skip_rate": skip_rate,
            "new_artists": new_artists_count,
            "new_artist_share": round(new_artists_count / max(distinct_artists, 1) * 100, 1),
            "top5_artist_concentration": top5_concentration,
            "plays_per_track": round(qualified_plays / max(distinct_tracks, 1), 2),
            "top_month": top_month_period.strftime("%B %Y"),
            "top_month_hours": round(float(monthly_df.loc[top_month_period, "hours"]), 1),
            "top_weekday": top_weekday,
            "top_hour": f"{top_hour:02d}:00 UTC",
            "persona": top_persona,
        },
        "charts": {
            "monthly": {
                "labels": [p.strftime("%Y-%m") for p in monthly_df.index],
                "hours": [round(float(x), 2) for x in monthly_df["hours"]],
                "plays": [int(x) for x in monthly_df["plays"]],
            },
            "calendar_months": {
                "labels": MONTH_NAMES,
                "hours": [round(float(x), 2) for x in by_calendar_month.values],
            },
            "weekday": {
                "labels": WEEKDAY_ORDER,
                "hours": [round(float(x), 2) for x in weekday_df["hours"]],
                "plays": [int(x) for x in weekday_df["plays"]],
            },
            "hourly": {
                "labels": [f"{h:02d}:00" for h in range(24)],
                "hours": [round(float(x), 2) for x in hourly_df["hours"]],
                "plays": [int(x) for x in hourly_df["plays"]],
            },
            "time_of_day": {
                "labels": list(tod_Split.keys()),
                "hours": list(tod_Split.values()),
            },
            "heatmap": {
                "weekdays": WEEKDAY_ORDER,
                "hours": [f"{h:02d}:00" for h in range(24)],
                "z": heatmap_matrix.values.tolist(),
            },
        },
        "tables": {
            "top_tracks": [
                {
                    "track": str(row.track),
                    "artist": str(row.artist),
                    "album": str(row.album),
                    "plays": int(row.qualified_plays),
                    "minutes": round(float(row.minutes_listened), 1),
                    "skip_rate": round(float(row.skip_rate), 1),
                }
                for row in top_tracks_df.itertuples()
            ],
            "top_artists": [
                {
                    "artist": str(row.artist),
                    "plays": int(row.qualified_plays),
                    "minutes": round(float(row.minutes_listened), 1),
                    "distinct_tracks": int(row.distinct_tracks),
                    "skip_rate": round(float(row.skip_rate), 1),
                }
                for row in top_artists_df.itertuples()
            ],
            "top_albums": [
                {
                    "album": str(row.album),
                    "artist": str(row.artist),
                    "plays": int(row.qualified_plays),
                    "minutes": round(float(row.minutes_listened), 1),
                }
                for row in top_albums_df.itertuples()
            ],
            "most_skipped_artists": [
                {
                    "artist": str(row.artist),
                    "events": int(row.events),
                    "skip_rate": round(float(row.skip_rate), 1),
                }
                for row in most_skipped_df.itertuples()
            ],
            "least_skipped_artists": [
                {
                    "artist": str(row.artist),
                    "plays": int(row.qualified_plays),
                    "skip_rate": round(float(row.skip_rate), 1),
                }
                for row in least_skipped_df.itertuples()
            ],
            "countries": countries,
            "reasons": reason_list,
        },
    }


# Cache reports in memory for instant tab switching
REPORT_CACHE = {"all": build_period_report("All-Time Spotify Wrapped", ALL_EVENTS, ALL_TRACKS, year_int=None)}
for yr in AVAILABLE_YEARS:
    yr_events = ALL_EVENTS.loc[ALL_EVENTS["year"] == yr]
    yr_tracks = ALL_TRACKS.loc[ALL_TRACKS["year"] == yr]
    REPORT_CACHE[str(yr)] = build_period_report(f"{yr} Spotify Wrapped", yr_events, yr_tracks, year_int=yr)


@app.route("/")
def index():
    default_y2 = AVAILABLE_YEARS[-1] if AVAILABLE_YEARS else None
    default_y1 = AVAILABLE_YEARS[-2] if len(AVAILABLE_YEARS) >= 2 else default_y2
    return render_template(
        "index.html",
        years=AVAILABLE_YEARS,
        default_y1=default_y1,
        default_y2=default_y2,
    )


@app.route("/api/report/<period>")
def get_report(period):
    if period not in REPORT_CACHE:
        return jsonify({"error": f"Unknown period '{period}'"}), 404
    return jsonify(REPORT_CACHE[period])


@app.route("/api/compare")
def compare_years():
    y1 = request.args.get("year1", type=int)
    y2 = request.args.get("year2", type=int)
    if str(y1) not in REPORT_CACHE or str(y2) not in REPORT_CACHE:
        return jsonify({"error": "Please select two valid years to compare."}), 400

    r1 = REPORT_CACHE[str(y1)]
    r2 = REPORT_CACHE[str(y2)]

    # Compute artist movers between Year 1 and Year 2
    t1 = ALL_TRACKS.loc[ALL_TRACKS["year"] == y1]
    t2 = ALL_TRACKS.loc[ALL_TRACKS["year"] == y2]

    a1 = t1.groupby("artist")["ms_played"].sum().div(60_000)
    a2 = t2.groupby("artist")["ms_played"].sum().div(60_000)
    combined_artists = pd.DataFrame({"y1_min": a1, "y2_min": a2}).fillna(0.0)
    combined_artists["diff_min"] = combined_artists["y2_min"] - combined_artists["y1_min"]

    biggest_risers = (
        combined_artists.sort_values("diff_min", ascending=False)
        .head(8)
        .reset_index()
    )
    biggest_dropoffs = (
        combined_artists.sort_values("diff_min", ascending=True)
        .head(8)
        .reset_index()
    )

    top20_y1 = set(a1.sort_values(ascending=False).head(20).index)
    top20_y2 = set(a2.sort_values(ascending=False).head(20).index)
    shared_top = sorted(top20_y1 & top20_y2, key=lambda art: a2.get(art, 0), reverse=True)

    return jsonify(
        {
            "year1": r1,
            "year2": r2,
            "movers": {
                "shared_top20_artists": [
                    {
                        "artist": art,
                        "y1_min": round(float(a1[art]), 1),
                        "y2_min": round(float(a2[art]), 1),
                    }
                    for art in shared_top
                ],
                "risers": [
                    {
                        "artist": str(row.artist),
                        "y1_min": round(float(row.y1_min), 1),
                        "y2_min": round(float(row.y2_min), 1),
                        "diff_min": round(float(row.diff_min), 1),
                    }
                    for row in biggest_risers.itertuples()
                    if row.diff_min > 0
                ],
                "dropoffs": [
                    {
                        "artist": str(row.artist),
                        "y1_min": round(float(row.y1_min), 1),
                        "y2_min": round(float(row.y2_min), 1),
                        "diff_min": round(float(row.diff_min), 1),
                    }
                    for row in biggest_dropoffs.itertuples()
                    if row.diff_min < 0
                ],
            },
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)