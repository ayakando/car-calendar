from flask import Flask, request, redirect, url_for, render_template_string
import csv
import html
import os
import calendar
from datetime import datetime, date

app = Flask(__name__)

CSV_FILE = "reservations.csv"
WEEKDAYS_JP = ["月", "火", "水", "木", "金", "土", "日"]


def ensure_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "利用日", "開始", "終了", "使用者", "行先", "備考", "登録日時"])


def read_rows():
    ensure_csv()
    rows = []
    with open(CSV_FILE, "r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    rows.sort(key=lambda r: (r["利用日"], r["開始"], r["終了"], r["id"]))
    return rows


def write_rows(rows):
    with open(CSV_FILE, "w", newline="", encoding="utf-8-sig") as f:
        fieldnames = ["id", "利用日", "開始", "終了", "使用者", "行先", "備考", "登録日時"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def next_id(rows):
    max_id = 0
    for r in rows:
        try:
            max_id = max(max_id, int(r["id"]))
        except Exception:
            pass
    return str(max_id + 1)


def overlaps(date1, start1, end1, date2, start2, end2):
    if date1 != date2:
        return False
    return max(start1, start2) < min(end1, end2)


def validate_form(data):
    required = ["use_date", "start_time", "end_time", "user_name"]
    for key in required:
        if not data.get(key, "").strip():
            return False, "必須項目が未入力です。"

    use_date = data["use_date"].strip()
    start_time = data["start_time"].strip()
    end_time = data["end_time"].strip()

    try:
        datetime.strptime(use_date, "%Y-%m-%d")
        datetime.strptime(start_time, "%H:%M")
        datetime.strptime(end_time, "%H:%M")
    except ValueError:
        return False, "日付または時間の形式が正しくありません。"

    if start_time >= end_time:
        return False, "終了時刻は開始時刻より後にしてください。"

    return True, ""


def add_reservation(data):
    ok, msg = validate_form(data)
    if not ok:
        return False, msg

    rows = read_rows()
    for r in rows:
        if overlaps(
            data["use_date"].strip(),
            data["start_time"].strip(),
            data["end_time"].strip(),
            r["利用日"],
            r["開始"],
            r["終了"],
        ):
            return False, f"その時間帯はすでに予約があります。（{r['利用日']} {r['開始']}～{r['終了']} / {r['使用者']}）"

    new_row = {
        "id": next_id(rows),
        "利用日": data["use_date"].strip(),
        "開始": data["start_time"].strip(),
        "終了": data["end_time"].strip(),
        "使用者": data["user_name"].strip(),
        "行先": data.get("destination", "").strip(),
        "備考": data.get("notes", "").strip(),
        "登録日時": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    rows.append(new_row)
    write_rows(rows)
    return True, "予約を登録しました。"


def delete_reservation(reservation_id):
    rows = read_rows()
    before = len(rows)
    rows = [r for r in rows if r["id"] != reservation_id]
    if len(rows) == before:
        return False, "削除対象が見つかりませんでした。"
    write_rows(rows)
    return True, "予約を削除しました。"


def get_month_from_query():
    today = date.today()
    year = request.args.get("year", type=int, default=today.year)
    month = request.args.get("month", type=int, default=today.month)
    try:
        date(year, month, 1)
    except Exception:
        year, month = today.year, today.month
    return year, month


def build_calendar_data(rows, year, month):
    rows_by_date = {}
    for r in rows:
        rows_by_date.setdefault(r["利用日"], []).append(r)
    cal = calendar.Calendar(firstweekday=0)
    weeks = cal.monthdatescalendar(year, month)
    return weeks, rows_by_date


def month_nav(year, month, delta):
    if delta == -1:
        return (year - 1, 12) if month == 1 else (year, month - 1)
    if delta == 1:
        return (year + 1, 1) if month == 12 else (year, month + 1)
    return year, month


TEMPLATE = r"""
<!doctype html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>社用車予約フォーム</title>
<style>
body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Meiryo, sans-serif;
    margin: 0;
    background: #f5f7fb;
    color: #222;
}
.wrap {
    max-width: 1200px;
    margin: 0 auto;
    padding: 16px;
}
h1 {
    font-size: 28px;
    margin: 8px 0 16px;
}
h2 {
    margin: 0;
    font-size: 24px;
}
.card {
    background: #fff;
    border-radius: 14px;
    padding: 16px;
    box-shadow: 0 2px 12px rgba(0,0,0,.06);
    margin-bottom: 16px;
}
.grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
}
.field {
    display: flex;
    flex-direction: column;
    gap: 6px;
}
.field.full {
    grid-column: 1 / -1;
}
label {
    font-weight: 700;
    font-size: 14px;
}
input, textarea, button {
    font-size: 16px;
}
input, textarea {
    padding: 10px 12px;
    border: 1px solid #cfd6e4;
    border-radius: 10px;
    background: #fff;
    box-sizing: border-box;
    width: 100%;
}
textarea {
    min-height: 90px;
    resize: vertical;
}
button {
    border: none;
    border-radius: 10px;
    padding: 12px 18px;
    cursor: pointer;
    font-weight: 700;
}
.submit-btn {
    background: #2563eb;
    color: #fff;
    width: 100%;
}
.delete-btn {
    background: #ef4444;
    color: #fff;
    padding: 6px 10px;
    font-size: 13px;
    margin-top: 6px;
}
.msg {
    margin-bottom: 12px;
    padding: 12px 14px;
    border-radius: 10px;
    font-weight: 700;
}
.ok {
    background: #ecfdf3;
    color: #166534;
}
.error {
    background: #fef2f2;
    color: #991b1b;
}
.note {
    color: #555;
    font-size: 13px;
    line-height: 1.6;
}
.month-nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 12px;
    flex-wrap: wrap;
}
.nav-btn {
    display: inline-block;
    text-decoration: none;
    background: #2563eb;
    color: #fff;
    padding: 10px 14px;
    border-radius: 10px;
    font-weight: 700;
}
.table-wrap {
    overflow-x: auto;
}
.calendar-table {
    width: 100%;
    border-collapse: collapse;
    table-layout: fixed;
    min-width: 980px;
}
.calendar-table th, .calendar-table td {
    border: 1px solid #e5e7eb;
    vertical-align: top;
}
.calendar-table th {
    background: #f8fafc;
    padding: 10px 8px;
    text-align: center;
    font-size: 14px;
}
.calendar-table td {
    height: 150px;
    padding: 8px;
    background: #fff;
}
.calendar-table td.sat .day-number,
.calendar-table th.sat {
    color: #2563eb;
}
.calendar-table td.sun .day-number,
.calendar-table th.sun {
    color: #dc2626;
}
.calendar-table td.other-month {
    background: #f8fafc;
    color: #999;
}
.day-number {
    font-size: 20px;
    font-weight: 800;
    line-height: 1.1;
}
.day-week {
    font-size: 12px;
    margin-bottom: 6px;
    color: #666;
}
.entries {
    display: flex;
    flex-direction: column;
    gap: 6px;
}
.entry {
    border: 1px solid #dbe4f0;
    border-radius: 10px;
    padding: 8px;
    background: #f9fbff;
}
.entry-time {
    font-size: 13px;
    font-weight: 700;
}
.entry-user {
    font-size: 14px;
    font-weight: 800;
    margin-top: 2px;
}
.entry-dest {
    font-size: 12px;
    color: #555;
    margin-top: 2px;
    word-break: break-word;
}
@media (max-width: 720px) {
    .grid {
        grid-template-columns: 1fr;
    }
    h1 {
        font-size: 24px;
    }
    h2 {
        font-size: 20px;
    }
    .wrap {
        padding: 10px;
    }
    .card {
        padding: 12px;
    }
}
</style>
</head>
<body>
    <div class="wrap">
        <h1>社用車予約フォーム</h1>

        {% if message %}
        <div class="msg {{ 'error' if is_error else 'ok' }}">{{ message }}</div>
        {% endif %}

        <div class="card">
            <form method="post" action="{{ url_for('add') }}">
                <div class="grid">
                    <div class="field">
                        <label for="use_date">利用日 *</label>
                        <input id="use_date" name="use_date" type="date" required>
                    </div>

                    <div class="field">
                        <label for="user_name">使用者 *</label>
                        <input id="user_name" name="user_name" type="text" placeholder="例：安藤" required>
                    </div>

                    <div class="field">
                        <label for="start_time">開始時間 *</label>
                        <input id="start_time" name="start_time" type="time" required>
                    </div>

                    <div class="field">
                        <label for="end_time">終了時間 *</label>
                        <input id="end_time" name="end_time" type="time" required>
                    </div>

                    <div class="field full">
                        <label for="destination">行先</label>
                        <input id="destination" name="destination" type="text" placeholder="例：○○現場、法務局">
                    </div>

                    <div class="field full">
                        <label for="notes">備考</label>
                        <textarea id="notes" name="notes" placeholder="例：直帰予定、荷物あり"></textarea>
                    </div>

                    <input type="hidden" name="year" value="{{ year }}">
                    <input type="hidden" name="month" value="{{ month }}">

                    <div class="field full">
                        <button class="submit-btn" type="submit">予約を登録する</button>
                    </div>
                </div>
            </form>

            <p class="note">
                ※ 曜日つきの月間カレンダー表示です。<br>
                ※ 同じ日・同じ時間帯に重なる予約は登録できません。<br>
                ※ 無料公開テスト用です。公開URLを知っている人は触れてしまうので、本番前にパスワード化推奨です。
            </p>
        </div>

        <div class="card">
            <div class="month-nav">
                <a class="nav-btn" href="{{ url_for('index', year=prev_year, month=prev_month) }}">← 前月</a>
                <h2>{{ year }}年{{ month }}月 予約カレンダー</h2>
                <a class="nav-btn" href="{{ url_for('index', year=next_year, month=next_month) }}">翌月 →</a>
            </div>

            <div class="table-wrap">
                <table class="calendar-table">
                    <thead>
                        <tr>
                            {% for i, wd in weekdays %}
                            <th class="{{ 'sat' if i == 5 else 'sun' if i == 6 else '' }}">{{ wd }}</th>
                            {% endfor %}
                        </tr>
                    </thead>
                    <tbody>
                        {% for week in weeks %}
                        <tr>
                            {% for d in week %}
                            {% set date_str = d.strftime('%Y-%m-%d') %}
                            {% set day_rows = rows_by_date.get(date_str, []) %}
                            {% set other = d.month != month %}
                            {% set wday = d.weekday() %}
                            {% set extra_class = 'sat' if wday == 5 else 'sun' if wday == 6 else '' %}
                            <td class="{{ 'other-month' if other else '' }} {{ extra_class }}">
                                <div class="day-number">{{ d.day }}</div>
                                <div class="day-week">{{ weekdays[wday][1] }}</div>
                                <div class="entries">
                                    {% for r in day_rows %}
                                    <div class="entry">
                                        <div class="entry-time">{{ r['開始'] }}〜{{ r['終了'] }}</div>
                                        <div class="entry-user">{{ r['使用者'] }}</div>
                                        <div class="entry-dest">{{ r['行先'] }}</div>
                                        <form method="post" action="{{ url_for('delete') }}">
                                            <input type="hidden" name="id" value="{{ r['id'] }}">
                                            <input type="hidden" name="year" value="{{ year }}">
                                            <input type="hidden" name="month" value="{{ month }}">
                                            <button type="submit" class="delete-btn">削除</button>
                                        </form>
                                    </div>
                                    {% endfor %}
                                </div>
                            </td>
                            {% endfor %}
                        </tr>
                        {% endfor %}
                    </tbody>
                </table>
            </div>
        </div>
    </div>
</body>
</html>
"""


@app.route("/")
def index():
    year, month = get_month_from_query()
    rows = read_rows()
    weeks, rows_by_date = build_calendar_data(rows, year, month)
    prev_year, prev_month = month_nav(year, month, -1)
    next_year, next_month = month_nav(year, month, 1)

    message = request.args.get("message", "")
    is_error = request.args.get("error", "0") == "1"

    return render_template_string(
        TEMPLATE,
        message=html.escape(message),
        is_error=is_error,
        year=year,
        month=month,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        weeks=weeks,
        rows_by_date=rows_by_date,
        weekdays=list(enumerate(WEEKDAYS_JP)),
    )


@app.route("/add", methods=["POST"])
def add():
    ok, msg = add_reservation(request.form)
    year = request.form.get("year", "")
    month = request.form.get("month", "")
    return redirect(url_for("index", year=year, month=month, message=msg, error="0" if ok else "1"))


@app.route("/delete", methods=["POST"])
def delete():
    reservation_id = request.form.get("id", "").strip()
    ok, msg = delete_reservation(reservation_id)
    year = request.form.get("year", "")
    month = request.form.get("month", "")
    return redirect(url_for("index", year=year, month=month, message=msg, error="0" if ok else "1"))


if __name__ == "__main__":
    ensure_csv()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
