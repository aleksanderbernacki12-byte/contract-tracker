"""Ask questions across a folder of contracts and get answers that quote the clause they rest on.

The pieces, in the order a question passes through them:
- chunking.py splits each contract into clause-sized chunks that remember their heading and page.
- index.py keeps the chunks in SQLite: an FTS5 table for keyword search and, optionally, embeddings.
- retrieval.py finds candidates both ways and merges the two rankings with reciprocal rank fusion.
- answer.py asks the model to answer from those chunks only, then checks in plain code that every quote it cites
  is really in a chunk it was given. An answer that fails the check is withheld, never shown as an answer.
"""
