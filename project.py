# IMPORT REQUESTS, SQLITE3, PANDAS, STREAMLIT, TIME

import requests
import sqlite3
import pandas as pd
import streamlit as st
import time

API_KEY = "2b36e286-db1f-4d5c-adbc-afb0ec1a8d96"
BASE_URL = "https://api.harvardartmuseums.org/object"
CLASS_URL = "https://api.harvardartmuseums.org/classification"

st.set_page_config(layout="wide")
st.markdown("<h1 style='text-align: center; color: yellow;'>🎨🖼️ Harvard’s Artifacts Collection</h1>", unsafe_allow_html=True)

# FETCH RECORDS FOR A CLASSIFICATION

def fetch_data(classification, max_records=2500):
    """Fetch up to max_records for given classification (synchronous)."""
    records = []
    page = 1
    page_size = 100
    while len(records) < max_records:
        params = {
            "apikey": API_KEY,
            "size": page_size,
            "page": page,
            "classification": classification
        }
        try:
            r = requests.get(BASE_URL, params=params, timeout=30)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            st.error(f"Network/API error: {e}")
            break

        page_records = data.get("records", [])
        if not page_records:
            break
        records.extend(page_records)

        if len(page_records) < page_size:
            break
        page += 1
        time.sleep(0.1)  # polite
    return records[:max_records]

# SPLIT DATA INTO 3 LISTS

def artifacts_details(records):
    """Extract metadata, media, colors lists from raw API records."""
    metadata, media, colors = [], [], []
    for r in records:
        # metadata
        metadata.append({
            "id": r.get("id"),
            "title": r.get("title"),
            "culture": r.get("culture"),
            "period": r.get("period"),
            "century": r.get("century"),
            "medium": r.get("medium"),
            "dimensions": r.get("dimensions"),
            "description": r.get("description"),
            "department": r.get("department"),
            "classification": r.get("classification"),
            "accessionyear": r.get("accessionyear"),
            "accessionmethod": r.get("accessionmethod")
        })
        objid = r.get("id")  # use record id as objectid to link tables
        # media
        media.append({
            "objectid": objid,
            "imagecount": r.get("imagecount"),
            "mediacount": r.get("mediacount"),
            "colorcount": r.get("colorcount"),
            "rank_num": r.get("rank"),
            "datebegin": r.get("datebegin"),
            "dateend": r.get("dateend")
        })
        # colors
        colors_list = r.get("colors")
        if isinstance(colors_list, list):
            for c in colors_list:
                colors.append({
                    "objectid": objid,
                    "color": c.get("color"),
                    "spectrum": c.get("spectrum"),
                    "hue": c.get("hue"),
                    "percent": c.get("percent"),
                    "css3": c.get("css3")
                })
    return metadata, media, colors

# CREATE DATABASE TABLES

def create_tables(conn):
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS artifacts_metadata(
            id INTEGER PRIMARY KEY,
            title TEXT,
            culture TEXT,
            period TEXT,
            century TEXT,
            medium TEXT,
            dimensions VARCHAR(75),
            description TEXT,
            department TEXT,
            classification TEXT,
            accessionyear INTEGER,
            accessionmethod TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS artifacts_media(
            objectid INTEGER,
            imagecount INTEGER,
            mediacount INTEGER,
            colorcount INTEGER,
            rank_num INTEGER,
            datebegin INTEGER,
            dateend INTEGER,
            FOREIGN KEY(objectid) REFERENCES artifacts_metadata(id)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS artifacts_colors(
            objectid INTEGER,
            color TEXT,
            spectrum TEXT,
            hue TEXT,
            percent REAL,
            css3 TEXT,
            FOREIGN KEY(objectid) REFERENCES artifacts_metadata(id)
        )
    """)
    conn.commit()

# INSERT VALUES INTO DATABASE

def insert_values(conn, metadata, media, colors):
    cur = conn.cursor()
    insert_metadata = """
        INSERT OR IGNORE INTO artifacts_metadata
        (id,title,culture,period,century,medium,dimensions,description,department,classification,accessionyear,accessionmethod)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
    """
    insert_media = """
        INSERT INTO artifacts_media
        (objectid,imagecount,mediacount,colorcount,rank_num,datebegin,dateend)
        VALUES (?,?,?,?,?,?,?)
    """
    insert_colors = """
        INSERT INTO artifacts_colors
        (objectid,color,spectrum,hue,percent,css3)
        VALUES (?,?,?,?,?,?)
    """
    meta_tuples = [
        (m.get("id"), m.get("title"), m.get("culture"), m.get("period"), m.get("century"),
         m.get("medium"), m.get("dimensions"), m.get("description"), m.get("department"),
         m.get("classification"), m.get("accessionyear"), m.get("accessionmethod"))
        for m in metadata
    ]
    media_tuples = [
        (m.get("objectid"), m.get("imagecount"), m.get("mediacount"), m.get("colorcount"),
         m.get("rank_num"), m.get("datebegin"), m.get("dateend"))
        for m in media
    ]
    colors_tuples = [
        (c.get("objectid"), c.get("color"), c.get("spectrum"), c.get("hue"), c.get("percent"), c.get("css3"))
        for c in colors
    ]

    try:
        cur.executemany(insert_metadata, meta_tuples)
    except Exception as e:
        st.warning(f"Warning inserting metadata: {e}")
    try:
        cur.executemany(insert_media, media_tuples)
    except Exception as e:
        st.warning(f"Warning inserting media: {e}")
    try:
        cur.executemany(insert_colors, colors_tuples)
    except Exception as e:
        st.warning(f"Warning inserting colors: {e}")

    conn.commit()

# STREAMLIT UI 

classification = st.text_input("Type a classification to fetch data:")

fetch_btn = st.button("Fetch & Store Data")

if fetch_btn:
    if not classification:
        st.warning("Please type a classification first.")
    else:
        with st.spinner("Fetching data from Harvard API..."):
            records = fetch_data(classification, 2500)

        if not records:
            st.warning(f"No records found for classification: '{classification}'. Try a different one.")
        else:
            conn = sqlite3.connect("classifications.db", timeout=30)
            create_tables(conn)
            metadata, media, colors = artifacts_details(records)
            insert_values(conn, metadata, media, colors)
            conn.close()

            st.success(f"Inserted {len(metadata)} metadata records, {len(media)} media records, {len(colors)} colors records")

            # Display DataFrames
            df_meta = pd.DataFrame(metadata)
            df_media = pd.DataFrame(media)
            df_colors = pd.DataFrame(colors)

            st.subheader("Artifacts Metadata")
            st.dataframe(df_meta.head(2500))
            st.subheader("Artifacts Media")
            st.dataframe(df_media.head(2500))
            st.subheader("Artifacts Colors")
            st.dataframe(df_colors)

# RUN QUERIES IN STREAMLIT

import sqlite3
import pandas as pd
import streamlit as st

# Connect to SQLite database
conn = sqlite3.connect('classifications.db')
cur = conn.cursor()

st.subheader("SQL Queries")

query_options = [
    "1.List all artifacts from the 11th century belonging to Byzantine culture.",
    "2.What are the unique cultures represented in the artifacts?",
    "3.List all artifacts from the Archaic Period",
    "4.List artifact titles ordered by accession year in descending order.",
    "5.How many artifacts are there per department?",
    "6.Which artifacts have more than 1 image",
    "7.What is the Average rank of all artifacts",
    "8.Which artifacts have a higher Colorcount than mediacount",
    "9.List all artifacts from 1500 to 1600",
    "10.How many artifacts have no media files",
    "11.What are all the distinct hues used in the dataset?",
    "12.What are the Top 5 most used colors by frequency",
    "13.What is the average coverage percentage for each hue?",
    "14.List all Colors used for a given artifact ID",
    "15.What is the total number of color entries in the dataset?",
    "16.List artifact titles and hues for all artifacts belonging to Byzantine culture",
    "17.List each artifact title with its associated hues", 
    "18.Get artifact titles, cultures and media rank where the period is not null",
    "19.Find artifact titles ranked in the top 10 that include the color hue Grey", 
    "20.How many artifacts exist per classification and what is the average media count for each?",
    "21.Select artifacts media tables?",
    "22.List unique culture ",
    "23.List all title ",
    "24.Count total image",
    "25.Display only accessionyear and accessionmethod columns from the artifacts_metadata table"
]

query = st.selectbox("Select a query", query_options)

# QUERY EXECUTION

if query == query_options[0]:
    cur.execute("""SELECT * FROM artifacts_metadata 
                   WHERE century='11th century' AND culture='Byzantine'""")

elif query == query_options[1]:
    cur.execute("""SELECT DISTINCT culture FROM artifacts_metadata""")

elif query == query_options[2]:
    cur.execute("""SELECT * FROM artifacts_metadata WHERE period = 'Archaic period'""")

elif query == query_options[3]:
    cur.execute("""SELECT title, accessionyear 
                   FROM artifacts_metadata 
                   ORDER BY accessionyear DESC""")

elif query == query_options[4]:
    cur.execute("""SELECT department, COUNT(*) AS artifact_count 
                   FROM artifacts_metadata 
                   GROUP BY department""")

elif query == query_options[5]:
    cur.execute("""SELECT * FROM artifacts_media WHERE imagecount > 1""")

elif query == query_options[6]:
    cur.execute("""SELECT AVG(rank_num) AS avg_rank FROM artifacts_media""")

elif query == query_options[7]:
    cur.execute("""SELECT * FROM artifacts_media WHERE colorcount > mediacount""")

elif query == query_options[8]:
    cur.execute("""SELECT * FROM artifacts_media 
                   WHERE datebegin >= 1500 AND dateend <= 1600""")

elif query == query_options[9]:
    cur.execute("""SELECT * FROM artifacts_media WHERE mediacount=0""")

elif query == query_options[10]:
    cur.execute("""SELECT DISTINCT hue FROM artifacts_colors""")

elif query == query_options[11]:
    cur.execute("""SELECT color, COUNT(*) AS freq 
                   FROM artifacts_colors 
                   GROUP BY color 
                   ORDER BY freq DESC LIMIT 5""")

elif query == query_options[12]:
    cur.execute("""SELECT hue, AVG(percent) AS avg_coverage 
                   FROM artifacts_colors 
                   GROUP BY hue""")

elif query == query_options[13]:
    artifact_id = st.number_input("Enter Artifact ID", min_value=1, step=1)
    cur.execute("""SELECT * FROM artifacts_colors WHERE objectid=?""", (artifact_id,))

elif query == query_options[14]:
    cur.execute("""SELECT COUNT(*) AS total_colors FROM artifacts_colors""")

elif query == query_options[15]:
    cur.execute("""SELECT m.title, c.hue 
                   FROM artifacts_metadata m 
                   JOIN artifacts_colors c ON m.id=c.objectid 
                   WHERE m.culture='Byzantine'""")

elif query == query_options[16]:
    cur.execute("""SELECT m.title, c.hue 
                   FROM artifacts_metadata m 
                   JOIN artifacts_colors c ON m.id=c.objectid""")

elif query == query_options[17]:
    cur.execute("""SELECT m.title, m.culture, a.rank_num 
                   FROM artifacts_metadata m 
                   JOIN artifacts_media a ON m.id=a.objectid 
                   WHERE m.period IS NOT NULL""")

elif query == query_options[18]:
    cur.execute("""SELECT m.title 
                   FROM artifacts_metadata m 
                   JOIN artifacts_colors c ON m.id=c.objectid 
                   WHERE c.hue='Grey' 
                   LIMIT 10""")


elif query == query_options[19]:
    cur.execute("""SELECT m.classification, COUNT(*) AS artifact_count,AVG(a.mediacount) AS avg_mediacount
                   FROM artifacts_metadata m 
                   JOIN artifacts_media a ON m.id=a.objectid 
                   GROUP BY m.classification""") 
    
elif query == query_options[20]:
    cur.execute(""" SELECT * FROM artifacts_media""")

elif query ==query_options[21]:
    cur.execute("""SELECT distinct culture FROM artifacts_metadata """)

elif query == query_options[22]:
    cur.execute(""" SELECT title FROM artifacts_metadata """)

elif query == query_options[23]:
    cur.execute(""" SELECT COUNT(*) AS imagecount FROM artifacts_media""")

elif query == query_options[24]:
    cur.execute(""" SELECT accessionyear ,accessionmethod FROM artifacts_metadata """)

# DISPLAY RESULTS 

result = cur.fetchall()
if result:
    df = pd.DataFrame(result, columns=[i[0] for i in cur.description])
    st.dataframe(df)
else:
    st.warning("No results found for this query.")





