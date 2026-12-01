from datetime import date

import requests
import streamlit as st

# הגדרות עמוד
st.set_page_config(page_title="מזג אוויר", page_icon="🌤️")
st.markdown("""
<style>
/* כל האפליקציה מימין לשמאל */
.stApp { direction: rtl; }
/* כותרות, טקסטים, תוויות ומספרים – מיושרים לימין */
h1, h2, h3, p, label, li,
[data-testid="stMetric"], [data-testid="stCaptionContainer"], [data-testid="stTable"] {
    direction: rtl;
    text-align: right !important;
}
/* גרף ו-JSON נשארים משמאל לימין (מספרים וקוד) */
[data-testid="stJson"], [data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {
    direction: ltr;
    text-align: left !important;
}
</style>
""", unsafe_allow_html=True)

# קודי מזג אוויר שה-API מחזיר → תיאור ואייקון
CODES = {0: ("בהיר", "☀️"), 1: ("בהיר ברובו", "🌤️"), 2: ("מעונן חלקית", "⛅"), 3: ("מעונן", "☁️"),
         45: ("ערפל", "🌫️"), 48: ("ערפל", "🌫️"), 51: ("טפטוף", "🌦️"), 53: ("טפטוף", "🌦️"),
         55: ("טפטוף", "🌧️"), 61: ("גשם קל", "🌦️"), 63: ("גשם", "🌧️"), 65: ("גשם כבד", "🌧️"),
         71: ("שלג", "🌨️"), 73: ("שלג", "🌨️"), 75: ("שלג כבד", "❄️"), 80: ("ממטרים", "🌦️"),
         81: ("ממטרים", "🌧️"), 82: ("ממטרים עזים", "⛈️"), 95: ("סופת רעמים", "⛈️")}

# שמות הימים בעברית (בפייתון יום שני = 0)
WEEKDAYS = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]

# אני בן אדם שקר לו: ההמלצות מחמירות ב-3 מעלות (אפשר לשנות ל-4 או 5)
cold = 3


# --- חיבור API מס' 1: שם עיר ← קואורדינטות ---
def find_city(name):
    answer = requests.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={"name": name, "count": 10, "language": "he", "countryCode": "IL"},
        timeout=10,
    )
    return answer.json().get("results", [])


# --- חיבור API מס' 2: קואורדינטות ← מזג אוויר ---
def get_weather(lat, lon):
    answer = requests.get(
        "https://api.open-meteo.com/v1/forecast",
        params={
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            # תחזית לפי שעות לכל 7 הימים
            "hourly": "temperature_2m,apparent_temperature,precipitation_probability,wind_speed_10m,weather_code",
            "timezone": "auto",
        },
        timeout=10,
    )
    return answer.json()


# ============ המלצות לבוש ============

# חלקי היום: שם, שעת התחלה, שעת סיום
PARTS_OF_DAY = [("🌅 בוקר", 7, 11), ("☀️ צהריים", 12, 16), ("🌙 ערב", 17, 22)]


def clothes_for(feels):
    """מקבל טמפרטורה מורגשת ומחזיר המלצת לבוש"""
    if feels >= 28:
        return "חולצה קצרה, מכנסיים קצרים, כובע ומים"
    if feels >= 22:
        return "חולצה קצרה"
    if feels >= 17:
        return "חולצה קצרה ושכבה דקה מעליה"
    if feels >= 12:
        return "סוודר או ג'קט קל"
    return "מעיל חם"


def day_hours(data, day):
    """שולף מהתשובה של ה-API את כל השעות של יום מסוים (day = '2026-12-01')"""
    h = data["hourly"]
    hours = []
    for i, time in enumerate(h["time"]):
        if time.startswith(day):
            hours.append({
                "hour": int(time[11:13]),
                "temp": h["temperature_2m"][i],
                "feels": h["apparent_temperature"][i],
                "rain": h["precipitation_probability"][i] or 0,
                "wind": h["wind_speed_10m"][i],
                "code": h["weather_code"][i],
            })
    return hours


def part_advice(hours, start, end):
    """ממליץ מה ללבוש בחלק מסוים של היום"""
    part = [x for x in hours if start <= x["hour"] <= end]
    feels = sum(x["feels"] for x in part) / len(part)
    rain = max(x["rain"] for x in part)
    wind = max(x["wind"] for x in part)
    tips = [clothes_for(feels - cold)]
    if rain >= 40:
        tips.append("☂️ מטריה")
    if wind >= 30:
        tips.append("🌬️ מעיל רוח")
    return feels, rain, " + ".join(tips)


def bag_tip(hours):
    """בודק אם הערב יהיה קר בהרבה מהצהריים"""
    warmest_day = max(x["feels"] for x in hours if 8 <= x["hour"] <= 16)
    coldest_evening = min(x["feels"] for x in hours if 18 <= x["hour"] <= 23)
    if coldest_evening - cold < 18 and warmest_day - coldest_evening >= 3:
        st.warning(f"🎒 **קח משהו ארוך בתיק!** בצהריים ירגיש כמו {warmest_day:.0f}°, "
                   f"אבל בערב זה יורד ל-{coldest_evening:.0f}°")
    elif coldest_evening - cold < 15:
        st.info(f"🧥 הערב קר ({coldest_evening:.0f}°) – עדיף לצאת כבר מהבית עם משהו ארוך")
    else:
        st.success(f"👍 אין צורך במשהו ארוך – גם בערב ירגיש כמו {coldest_evening:.0f}°")


def day_label(i, day):
    """שם ללשונית: היום / מחר / רביעי 03/12"""
    if i == 0:
        return "היום"
    if i == 1:
        return "מחר"
    d = date.fromisoformat(day)
    return f"{WEEKDAYS[d.weekday()]} {d.day:02d}/{d.month:02d}"


def show_day(data, i):
    """מציג את כל הפירוט של יום אחד"""
    daily = data["daily"]
    day = daily["time"][i]
    desc, icon = CODES.get(daily["weather_code"][i], ("לא ידוע", "❔"))
    st.markdown(f"### {icon} {desc} · {daily['temperature_2m_max'][i]:.0f}° / "
                f"{daily['temperature_2m_min'][i]:.0f}° · גשם עד {daily['precipitation_probability_max'][i] or 0}%")

    hours = day_hours(data, day)

    # המלצות לבוש לאורך היום
    st.markdown("**👕 מה ללבוש?**")
    columns = st.columns(3)
    for column, (name, start, end) in zip(columns, PARTS_OF_DAY):
        feels, rain, advice = part_advice(hours, start, end)
        column.markdown(f"**{name}**  \nמרגיש כמו **{feels:.0f}°**  \nסיכוי לגשם: {rain}%  \n👉 {advice}")
    bag_tip(hours)

    # גרף לפי שעה
    st.caption("טמפרטורה לאורך היום:")
    st.line_chart({"שעה": [x["hour"] for x in hours],
                   "טמפרטורה": [x["temp"] for x in hours],
                   "מרגיש כמו": [x["feels"] for x in hours]}, x="שעה")

    # טבלה מלאה לפי שעה
    with st.expander("🕐 טמפרטורה לפי שעה"):
        st.table([
            {"שעה": f"{x['hour']:02d}:00",
             "מצב": " ".join(reversed(CODES.get(x["code"], ("לא ידוע", "❔")))),
             "טמפרטורה": f"{x['temp']:.0f}°",
             "מרגיש כמו": f"{x['feels']:.0f}°",
             "גשם": f"{x['rain']}%"}
            for x in hours
        ])


# --- המסך ---
st.title("🌤️ מזג אוויר")
city = st.text_input("הקלד שם עיר", "תל אביב")

if city:
    places = find_city(city)
    if not places:
        st.warning("לא נמצאה עיר בשם הזה")
        st.stop()

    # אם יש כמה ערים באותו שם – נותנים לבחור
    options = {f"{p['name']}, {p.get('country', '')}": p for p in places}
    place = options[st.selectbox("בחר מיקום", list(options))]

    data = get_weather(place["latitude"], place["longitude"])
    now = data["current"]
    desc, icon = CODES.get(now["weather_code"], ("לא ידוע", "❔"))

    # ---- עכשיו ----
    st.header(f"{icon} {place['name']} – {desc}")
    c1, c2, c3 = st.columns(3)
    c1.metric("טמפרטורה", f"{now['temperature_2m']:.0f}°")
    c2.metric("לחות", f"{now['relative_humidity_2m']}%")
    c3.metric("רוח", f"{now['wind_speed_10m']:.0f} קמ\"ש")

    # ---- פירוט לכל יום בשבוע: לשונית לכל יום ----
    st.subheader("📅 פירוט לשבוע הקרוב")
    days = data["daily"]["time"]
    tabs = st.tabs([day_label(i, day) for i, day in enumerate(days)])
    for i, tab in enumerate(tabs):
        with tab:
            show_day(data, i)

    # כדי ללמוד: מה בדיוק ה-API החזיר
    with st.expander("🔍 מה ה-API החזיר (JSON)"):
        st.json(data)
