# Retail Intelligence & Sales Analytics

A Streamlit portfolio project using the UCI Online Retail dataset.

## Features
- Interactive date, country, product-name, customer-ID and transaction-value filters
- Currency display in GBP or INR using an editable GBP-to-INR conversion rate
- Revenue, orders, unique customers and average order value
- Monthly and daily sales trends
- RFM customer segmentation and cohort retention
- Top products and country performance
- Data-quality report and CSV exports

## Currency note
The original UCI dataset records prices in GBP. INR is a display conversion using the editable rate in the sidebar. The app does **not** fetch a live exchange rate. For accurate reporting, enter a current rate from a source you trust. The original GBP values are retained in the data.

## Dataset setup
Download the UCI Online Retail dataset:
https://archive.ics.uci.edu/dataset/352/online+retail

Extract the Excel file and place it here:
`data/raw/Online Retail.xlsx`

The dataset is intentionally excluded from Git by `.gitignore` because it is large and is distributed separately. Cite the UCI dataset when presenting this project.

## Run locally (Windows PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m streamlit run app.py
```
Open `http://localhost:8501` if the browser does not open automatically.

## Upload to GitHub
1. Create a new repository on GitHub, for example `Retail-Intelligence-Analytics`.
2. In VS Code, open the project folder containing `app.py`.
3. Open Terminal in VS Code and run:
```powershell
git init
git add .
git commit -m "Initial retail intelligence dashboard"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/Retail-Intelligence-Analytics.git
git push -u origin main
```
Replace `YOUR-USERNAME` with your GitHub username. Do not upload the raw Excel dataset, virtual environment, passwords, or API keys.

## Project structure
```text
Retail_Intelligence_Project/
├── app.py
├── requirements.txt
├── README.md
├── src/
│   ├── __init__.py
│   └── analytics.py
├── data/raw/       # place Online Retail.xlsx here; ignored by Git
└── outputs/        # generated files; ignored by Git
```

## Data and metric notes
- Revenue = Quantity × UnitPrice.
- The source dataset has no product cost field, so profit is not calculated.
- Cancellation invoices and invalid/non-positive transaction rows are removed.
- Rows without CustomerID can contribute to sales totals but not RFM/cohort analysis.

Dataset: UCI Machine Learning Repository, Online Retail (CC BY 4.0).
