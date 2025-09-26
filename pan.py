from flask import Flask, render_template, request
import requests
import pandas as pd
import matplotlib.pyplot as plt
from collections import Counter
import os

pan = Flask(__name__)

# Function to fetch launches and payloads and build the DataFrame
def build_dataframe():
    launches_url = 'https://api.spacexdata.com/v4/launches'
    payloads_url = 'https://api.spacexdata.com/v4/payloads'
    local_api_url = 'http://127.0.0.1:5000/spacex_launches'

    try:
        # Try SpaceX API first
        launches = requests.get(launches_url, timeout=5).json()
        payloads = requests.get(payloads_url, timeout=5).json()
        payloads_dict = {p['id']: p['name'] for p in payloads}
        print("Fetched data from SpaceX API.")
    except Exception as e:
        print(f"SpaceX API failed: {e}. Trying local API...")
        try:
            # Fallback to local API
            launches = requests.get(local_api_url, timeout=5).json()
            payloads_dict = {}  # Already has payload names
            print("Fetched data from local API.")
        except Exception as e_local:
            print(f"Local API also failed: {e_local}")
            # As a last resort, return an empty DataFrame
            return pd.DataFrame(columns=['Flight Name', 'Flight Number', 'Success', 'Payloads', 'Date UTC'])

    data = []
    for launch in launches:
        flight_number = launch.get('flight_number')
        name = launch.get('name')
        date_utc = launch.get('date_utc')
        success = launch.get('success')
        payload_ids = launch.get('payloads', [])

        payload_names = [payloads_dict.get(pid, pid) for pid in payload_ids] if payloads_dict else payload_ids

        data.append({
            'Flight Name': name,
            'Flight Number': flight_number,
            'Success': success,
            'Payloads': payload_names,
            'Date UTC': date_utc
        })

    return pd.DataFrame(data)

# Global DataFrame
df_launches = build_dataframe()

# Routes remain unchanged
@pan.route("/")
def home():
    return render_template("home.html")

@pan.route("/insights", methods=['GET', 'POST'])
def insights():
    launch_data = None
    if request.method == 'POST':
        try:
            flight_number = int(request.form.get('flight_number', '').strip())
            result = df_launches[df_launches['Flight Number'] == flight_number]
            if not result.empty:
                row = result.iloc[0]
                launch_data = {
                    'flight_number': row['Flight Number'],
                    'name': row['Flight Name'],
                    'date_utc': row['Date UTC'],
                    'success': row['Success'],
                    'payloads': ', '.join(row['Payloads'])
                }
        except ValueError:
            launch_data = None
    return render_template('index.html', launch_data=launch_data)

@pan.route("/rawdata")
def rawdata():
    launch_data = df_launches.to_dict(orient='records')
    return render_template("table.html", launch_data=launch_data)

@pan.route("/charts")
def charts():
    return render_template("charts.html")

@pan.route('/piechart')
def piechart():
    counts = df_launches['Success'].value_counts().to_dict()
    success_count = counts.get(True, 0)
    failure_count = counts.get(False, 0)

    labels = ['Success', 'Failure']
    sizes = [success_count, failure_count]
    colors = ['#66b3ff', '#ff6666']
    explode = (0.1, 0)

    plt.figure(figsize=(7, 7))
    plt.pie(sizes, explode=explode, labels=labels, colors=colors,
            autopct='%1.1f%%', shadow=True, startangle=140)
    plt.title('Success vs Failure Distribution')
    plt.axis('equal')

    chart_path = os.path.join('static', 'pie_chart.png')
    plt.savefig(chart_path)
    plt.close()
    return render_template('piechart.html', chart_file='pie_chart.png')

@pan.route('/bargraph')
def bargraph():
    years = pd.to_datetime(df_launches['Date UTC']).dt.year
    counts = Counter(years)
    sorted_years = sorted(counts.keys())
    sorted_counts = [counts[year] for year in sorted_years]

    plt.figure(figsize=(10, 6))
    bars = plt.bar(sorted_years, sorted_counts, color='skyblue')
    plt.xticks(sorted_years, sorted_years)

    for bar in bars:
        yval = bar.get_height()
        plt.text(bar.get_x() + bar.get_width() / 2, yval, str(yval), ha='center', va='bottom')

    plt.title('Number of Launches per Year')
    plt.xlabel('Year')
    plt.ylabel('Number of Launches')
    plt.tight_layout()

    chart_path = os.path.join('static', 'bar_graph.png')
    plt.savefig(chart_path)
    plt.close()
    return render_template('bar.html', chart_file='bar_graph.png')

if __name__ == "__main__":
    pan.run(debug=True, port=8000)
