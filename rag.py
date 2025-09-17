import pandas as pd
import faiss
import torch
from sentence_transformers import SentenceTransformer
import google.generativeai as genai  
from dotenv import load_dotenv
import os

load_dotenv()

# get API key
api_key = os.getenv("API_KEY")

df = pd.read_csv("/content/Mitacs_Dataset_2024.csv")

# Merge into one searchable document
df["doc"] = df.apply(lambda row: f"""
Title: {row['Name']}
Description: {row['Description']}
Supervisor: {row['Faculty supervisor']}
Skills: {row['Skills']}
Academic background: {row['Student academic background']}
Institution: {row['Host Institution']} ({row['Host Province']})
Language: {row['Language']}
""", axis=1)

from tqdm import tqdm
import numpy as np

device = "cuda" if torch.cuda.is_available() else "cpu"
model = SentenceTransformer("sentence-transformers/multi-qa-mpnet-base-dot-v1", device=device)

docs = df["doc"].tolist()
batch_size = 64  # adjust depending on your GPU/CPU

embeddings = []
for i in tqdm(range(0, len(docs), batch_size), desc="Encoding docs"):
    batch = docs[i : i + batch_size]
    emb = model.encode(batch, convert_to_numpy=True, normalize_embeddings=True)
    embeddings.append(emb)

project_embeddings = np.vstack(embeddings)

dim = project_embeddings.shape[1]
index = faiss.IndexFlatIP(dim)
index.add(project_embeddings)

with open("resume.txt", "r") as f:
    resume_text = f.read()

resume_emb = model.encode([resume_text], convert_to_numpy=True, normalize_embeddings=True)

D, I = index.search(resume_emb, 30)
retrieved = df.iloc[I[0]]

client = genai.Client(api_key=api_key)  # Gemini setup

project_list = "\n\n".join(retrieved["doc"].tolist())
query = f"""
Here is my resume:
{resume_text}

Here are 30 candidate research projects:
{project_list}

Please select and rank the 10 best projects for me.
Explain briefly why each one is a strong fit (skills, research potential, career relevance).
"""

resp = client.models.generate_content(
    model="gemini-2.5-pro",
    contents=query
)

print(resp.text)
