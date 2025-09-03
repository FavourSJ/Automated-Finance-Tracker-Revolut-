import streamlit as st
import pandas as pd
import plotly.express as px
import json
import os
import re

st.set_page_config(page_title="Simple Finance App", page_icon="💰", layout="wide")

category_file = "categories.json"

# Initialize categories in session state
if "categories" not in st.session_state:
    st.session_state["categories"] = {"Uncategorised": []}

# Load categories from file if available
if os.path.exists(category_file):
    with open(category_file, "r") as f:
        st.session_state["categories"] = json.load(f)

def save_categories():
    with open(category_file, "w") as f:
        json.dump(st.session_state["categories"], f)

def categorise_transactions(df):
    df["Category"] = "Uncategorised"

    for category, keywords in st.session_state["categories"].items():
        if category == "Uncategorised" or not keywords:
            continue

        pattern = "|".join([re.escape(kw.strip().lower()) for kw in keywords])

        if "Description" in df.columns:
            mask = df["Description"].str.lower().str.contains(pattern, na=False)
            df.loc[mask, "Category"] = category

    return df

def add_keyword_to_category(category, keyword):
    keyword = keyword.strip()
    if keyword and keyword not in st.session_state["categories"][category]:
        st.session_state["categories"][category].append(keyword)
        save_categories()
        return True
    return False

def load_revolut_csv(file):
    try:
        df = pd.read_csv(file)
        df.columns = [col.strip().title() for col in df.columns]

        # Ensure Amount is float
        df["Amount"] = df["Amount"].astype(str).str.replace(",", "").astype(float)
        # Convert date
        if "Started Date" in df.columns:
            df["Started Date"] = pd.to_datetime(df["Started Date"], dayfirst=True, errors="coerce")
        else:
            st.error("CSV missing 'Started Date' column")
            return None

        # Categorise transactions
        df = categorise_transactions(df)
        return df
    except Exception as e:
        st.error(f"Error processing CSV: {str(e)}")
        return None

def main():
    st.title("Simple Finance Dashboard")

    uploaded_file = st.file_uploader("Upload your transaction CSV file", type=["csv"])

    if uploaded_file is not None:
        # Read CSV and normalize columns
        df = pd.read_csv(uploaded_file)
        df.columns = [col.strip().title() for col in df.columns]

        # Ensure mandatory columns exist
        mandatory_cols = ["Started Date", "Description", "Amount"]
        for col in mandatory_cols:
            if col not in df.columns:
                st.error(f"CSV missing required column: '{col}'")
                return

        # Convert 'Started Date' to datetime
        df["Started Date"] = pd.to_datetime(df["Started Date"], dayfirst=True, errors="coerce")

        # Add Category column if missing
        if "Category" not in df.columns:
            df["Category"] = "Uncategorised"

        # Categorise transactions
        df = categorise_transactions(df)

        # Split into expenses and payments
        expenses_df = df[df["Amount"] < 0].copy()
        payments_df = df[df["Amount"] > 0].copy()
        st.session_state["expenses_df"] = expenses_df.copy()

        # Tabs
        tab1, tab2 = st.tabs(["📉 Expenses (Debits)", "📈 Payments (Credits)"])

        with tab1:
            st.subheader("Manage Categories")
            new_category = st.text_input("New Category Name")
            add_button = st.button("Add Category")

            if add_button and new_category:
                if new_category not in st.session_state["categories"]:
                    st.session_state["categories"][new_category] = []
                    save_categories()
                    # Access current user info safely
                    user = st.experimental_user  # no parentheses
                    st.success(f"Added category '{new_category}'. Current user info: {user}")

            st.subheader("Your Expenses")

            # Only use columns that exist
            existing_cols = [col for col in ["Started Date", "Description", "Amount", "Category"]
                             if col in st.session_state["expenses_df"].columns]

            edited_df = st.data_editor(
                st.session_state["expenses_df"][existing_cols],
                column_config={
                    "Started Date": st.column_config.DateColumn("Started Date", format="DD/MM/YYYY"),
                    "Amount": st.column_config.NumberColumn("Amount", format="%.2f GBP"),
                    "Category": st.column_config.SelectboxColumn(
                        "Category",
                        options=list(st.session_state["categories"].keys())
                    ),
                },
                hide_index=True,
                use_container_width=True,
                key="Category_editor"
            )

            save_button = st.button("Apply Changes", type="primary")
            if save_button:
                st.session_state["expenses_df"].update(edited_df)
                st.write("Updated Expenses DataFrame:", st.session_state["expenses_df"])

            # --- PIE CHART ---
            st.subheader("Expenses by Category")
            category_sums = st.session_state["expenses_df"].groupby("Category")["Amount"].sum().abs()
            if not category_sums.empty:
                fig = px.pie(
                    names=category_sums.index,
                    values=category_sums.values,
                    title="Expenses by Category",
                    color_discrete_sequence=px.colors.sequential.Blues
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No expenses to display in the chart yet.")

            st.write(expenses_df)

        with tab2:
            st.subheader("Payments")
            st.write(payments_df)

    else:
        st.info("Please upload a CSV file to get started. Make sure it has 'Started Date', 'Description', and 'Amount' columns.")


if __name__ == "__main__":
    main()