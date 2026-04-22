import streamlit as st
import pandas as pd
import re
import pdfplumber
import pytesseract
from PIL import Image

# ===== FIX TESSERACT PATH (Windows) =====
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

st.set_page_config(page_title="KBK AI SYSTEM", layout="wide")
st.title("🚛 KBK Logistics — FULL AI SYSTEM")

# ================= GOOGLE SHEETS =================
st.subheader("🔗 Google Sheets")

sheet_link = st.text_input("Вставь ссылку Google Sheets")

def convert_link(link):
    match = re.search(r"/d/([a-zA-Z0-9-_]+)", link)
    if match:
        sheet_id = match.group(1)
        return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv"
    return None

@st.cache_data
def load_data(url):
    try:
        df = pd.read_csv(url)
    except:
        st.error("❌ Ошибка загрузки. Проверь доступ (Share → Anyone)")
        return pd.DataFrame()

    df.columns = [c.strip() for c in df.columns]

    df = df.rename(columns={
        "Rate": "income",
        " Rate ": "income",
        "Miles": "loaded_miles",
        "DH": "dh_miles"
    })

    def clean(col):
        return pd.to_numeric(
            df[col].astype(str)
            .str.replace("$", "")
            .str.replace(",", "")
            .str.replace("mi", ""),
            errors="coerce"
        ).fillna(0)

    for col in ["income", "loaded_miles", "dh_miles"]:
        if col in df.columns:
            df[col] = clean(col)
        else:
            df[col] = 0

    return df

df = pd.DataFrame()

if sheet_link:
    csv_url = convert_link(sheet_link)
    if csv_url:
        df = load_data(csv_url)

# ================= SETTINGS =================
st.sidebar.title("⚙️ Settings")

mpg = st.sidebar.number_input("MPG", 4.0, 10.0, 6.5)
fuel_price = st.sidebar.number_input("Fuel Price", 2.0, 6.0, 3.8)
toll_per_mile = st.sidebar.number_input("Toll per mile", 0.0, 1.0, 0.15)

driver_percent = st.sidebar.slider("Driver %", 0, 100, 30)
carrier_percent = st.sidebar.slider("Carrier %", 0, 100, 10)
fixed_cost = st.sidebar.number_input("Fixed Cost", 0, 1000, 150)

# ================= CALCULATIONS =================
if not df.empty:

    df["total_miles"] = df["loaded_miles"] + df["dh_miles"]

    df["fuel_cost"] = (df["total_miles"] / mpg) * fuel_price
    df["tolls"] = df["total_miles"] * toll_per_mile
    df["driver_pay"] = df["income"] * (driver_percent / 100)
    df["carrier_fee"] = df["income"] * (carrier_percent / 100)

    df["total_cost"] = df["fuel_cost"] + df["tolls"] + df["driver_pay"] + df["carrier_fee"] + fixed_cost
    df["profit"] = df["income"] - df["total_cost"]

    df["rpm"] = df["income"] / (df["loaded_miles"] + 1)

# ================= TABS =================
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 Dashboard",
    "📋 Data",
    "🤖 AI Loads",
    "📄 Statement",
    "📄 PDF / TEXT AI"
])

# ================= DASHBOARD =================
with tab1:
    if df.empty:
        st.warning("Вставь Google Sheets ссылку")
    else:
        st.metric("💰 Revenue", round(df["income"].sum(), 2))
        st.metric("📈 Profit", round(df["profit"].sum(), 2))
        st.metric("🚛 Miles", round(df["total_miles"].sum(), 2))
        st.line_chart(df["profit"])

# ================= DATA =================
with tab2:
    st.dataframe(df)

# ================= AI LOADS =================
with tab3:
    if df.empty:
        st.warning("Нет данных")
    else:
        for i, row in df.iterrows():
            st.subheader(f"🚚 Load {i+1}")

            st.write(f"Rate: ${round(row['income'],2)}")
            st.write(f"Miles: {round(row['total_miles'],2)}")
            st.write(f"Fuel: ${round(row['fuel_cost'],2)}")
            st.write(f"Tolls: ${round(row['tolls'],2)}")
            st.write(f"Profit: ${round(row['profit'],2)}")

            if row["profit"] < 0:
                st.error("❌ Убыточный")

            elif row["rpm"] < 2:
                st.warning("⚠️ Низкий RPM")

            else:
                st.success("✅ Хороший груз")

            if row["dh_miles"] > row["loaded_miles"] * 0.3:
                st.warning("⚠️ Много deadhead")

            # ===== AI RATE =====
            needed_rate = row["total_cost"] * 1.25
            st.info(f"🤖 Минимальный Rate: ${round(needed_rate,2)}")

            st.divider()

# ================= STATEMENT =================
with tab4:
    if df.empty:
        st.warning("Нет данных")
    else:
        st.text_area("Statement", f"""
TOTAL GROSS: ${round(df['income'].sum(),2)}

FUEL: ${round(df['fuel_cost'].sum(),2)}
TOLLS: ${round(df['tolls'].sum(),2)}
DRIVER: ${round(df['driver_pay'].sum(),2)}
CARRIER: ${round(df['carrier_fee'].sum(),2)}

NET: ${round(df['profit'].sum(),2)}
""", height=300)

# ================= PDF + OCR =================
with tab5:

    st.subheader("📄 Загрузить PDF или картинку")

    file = st.file_uploader("Upload", type=["pdf", "png", "jpg", "jpeg"])

    text = ""

    # ===== PDF =====
    if file and file.type == "application/pdf":
        with pdfplumber.open(file) as pdf:
            for page in pdf.pages:
                if page.extract_text():
                    text += page.extract_text()
                else:
                    img = page.to_image().original
                    text += pytesseract.image_to_string(img)

    # ===== IMAGE =====
    elif file:
        image = Image.open(file)
        text = pytesseract.image_to_string(image)

    # ===== TEXT INPUT =====
    raw_text = st.text_area("Или вставь текст вручную")

    if raw_text:
        text = raw_text

    if text:
        st.subheader("📄 Extracted Text")
        st.text(text)

        def find(label):
            match = re.search(rf"{label}.*?([\(\-\$\d\.,]+)", text, re.I)
            if match:
                val = match.group(1)
                val = val.replace(",", "").replace("$", "")
                val = val.replace("(", "-").replace(")", "")
                try:
                    return float(val)
                except:
                    return 0
            return 0

        gross = find("Total Gross") or find("Gross")
        fuel = find("Fuel Advance")
        insurance = find("Insurance")
        admin = find("Admin Fee")
        tolls = find("Toll Usage")
        carrier = find("Carrier Service Fee")

        expenses = fuel + insurance + admin + tolls + carrier
        net = gross - expenses

        st.subheader("🤖 AI ANALYSIS")

        st.write({
            "Gross": gross,
            "Expenses": expenses,
            "Net": net
        })

        if net < 0:
            st.error("❌ УБЫТОК")

        elif net < gross * 0.1:
            st.warning("⚠️ НИЗКАЯ ПРИБЫЛЬ")

        else:
            st.success("✅ ПРИБЫЛЬНЫЙ СТАТЕМЕНТ")