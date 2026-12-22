import chromadb
import ollama
from pathlib import Path
from astchunk import ASTChunkBuilder
import os
import requests
import subprocess

subprocess.run("cls" if os.name == "nt" else "clear", shell=True)


def retrieve(question: str, k: int = 5) -> list[dict]:
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_collection(name=COLLECTION_NAME)

    q_vec = ollama.embeddings(model=EMBED_MODEL, prompt=question)["embedding"]
    res = collection.query(
        query_embeddings=[q_vec],
        n_results=k,
    )

    hits = []
    for i in range(len(res["ids"][0])):
        hits.append({
            "id": res["ids"][0][i],
            "filepath": res["metadatas"][0][i].get("filepath", ""),
            "content": res["documents"][0][i],
            "distance": res["distances"][0][i],
        })
    return hits


def store_to_chroma(chunks: list[dict], vectors: list[list[float]]):
    client = chromadb.PersistentClient(path=CHROMA_PATH)
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    ids = [f"chunk_{i}" for i in range(len(chunks))]
    documents = [c["content"] for c in chunks]
    metadatas = [{"filepath": c.get("filepath", "")} for c in chunks]

    collection.add(
        ids=ids,
        embeddings=vectors,
        documents=documents,
        metadatas=metadatas,
    )
    # print(f"Stored {collection.count()} chunks in {CHROMA_PATH}")
    return collection


def embed_chunks(chunks: list[dict]) -> list[list[float]]:
    vectors = []
    for i, c in enumerate(chunks):
        resp = ollama.embeddings(model=EMBED_MODEL, prompt=c["content"])
        vectors.append(resp["embedding"])
        # print(f"embedded {i+1}/{len(chunks)}")
    return vectors


def collect_files(root: str, extensions=(".py",)) -> list[Path]:
    root_path = Path(root).resolve()
    files = [
        p for p in root_path.rglob("*")
        if p.is_file()
        and p.suffix in extensions
        and ".git" not in p.parts
        and "__pycache__" not in p.parts
        and ".venv" not in p.parts
        and "venv" not in p.parts
    ]
    return files

def chunk_files(files: list[Path], max_chunk_size: int = 1500) -> list[dict]:
    builder = ASTChunkBuilder(
        max_chunk_size=max_chunk_size,
        language="python",
        metadata_template="default",
    )
    all_chunks = []
    for f in files:
        try:
            code = f.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            print(f"skip {f}: {e}")
            continue

        chunks = builder.chunkify(
            code,
            repo_level_metadata={"filepath": str(f)},
            chunk_expansion=True,
        )
        for c in chunks:
            c["filepath"] = str(f)
        all_chunks.extend(chunks)
        # print(f"{f}: {len(chunks)} chunks")
    return all_chunks

def build_prompt(question: str, hits: list[dict]) -> str:
    context = "\n\n".join(
        f"--- {h['filepath']} ---\n{h['content']}" for h in hits
    )
    return (
        "You are a code assistant. Answer using ONLY the context below.\n"
        "Cite file paths. If the answer is not in the context, say so.\n\n"
        f"CONTEXT:\n{context}\n\n"
        f"QUESTION: {question}\n"
        "ANSWER:"
    )

def generate(question: str, hits: list[dict]) -> str:
    prompt = build_prompt(question, hits)
    resp = ollama.chat(
        model="qwen3-coder:30b",
        messages=[{"role": "user", "content": prompt}],
    )
    return resp["message"]["content"]

def get_context_length():
    models = requests.get("http://localhost:11434/api/ps").json()["models"]
    for m in models:
        if "qwen3-coder:30b" in m["name"]:
            return m["context_length"]
    return None


if __name__ == "__main__":
    if os.path.isdir("chroma_db"):
        CHROMA_PATH = "./chroma_db"
        COLLECTION_NAME = "codebase"
        EMBED_MODEL = "qwen3-embedding:0.6b"
        hits = retrieve("how can I define pipes in this code?", k=5)
        answer = generate("how can I define pipes in this code?", hits)
        print(answer)
        # print("Context window size:", get_context_length())
        print('finished')
    else:
        codebase_root = r"./DiGriPy/"  # <-- change this
        files = collect_files(codebase_root)
        # print(f"Found {len(files)} files")
        # for f in files:
        #     print(f)
        all_chunks = chunk_files(files)
        # print(f"Total chunks: {len(all_chunks)}")
        # print('#########################################################################')
        # for i in range(5):
        #     print(i)
        #     print("Sample:", all_chunks[i]["content"][:300] if all_chunks else "none")
        #     print('#########################################################################')
        # c = all_chunks[0]
        # print("KEYS:", c.keys())
        # print("FILEPATH:", c.get("filepath"))
        # print("CONTENT HEAD:", c["content"][:200])
        EMBED_MODEL = "qwen3-embedding:0.6b"
        vectors = embed_chunks(all_chunks)
        # print(f"Vectors: {len(vectors)}, dim: {len(vectors[0])}")
        ##############################################################
        CHROMA_PATH = "./chroma_db"
        COLLECTION_NAME = "codebase"
        collection = store_to_chroma(all_chunks, vectors)
        ##############################################################
        # hits = retrieve("what does simulation.py do?", k=5)
        # for h in hits:
        #     print(f"[{h['distance']:.4f}] {h['filepath']}")

        hits = retrieve("how can I define pipes in this code?", k=5)
        answer = generate("how can I define pipes in this code?", hits)
        print(answer)
        # print("Context window size:", get_context_length())
        print('finished')






