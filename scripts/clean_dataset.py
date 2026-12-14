#!/usr/bin/env python3
"""
Cleaning / packaging stage for the Daraz electronics reviews dataset.

Reads raw_reviews.jsonl (produced by `scrape_daraz_reviews.py collect`) and
writes, in this folder:
  - daraz_electronics_reviews.csv / .xlsx            (full cleaned dataset)
  - daraz_electronics_reviews_descriptive.csv / .xlsx (descriptive subset,
    word_count >= 8, the main ABSA training set)
  - summary.md                                        (dataset card)

Cleaning: dedupe by review_id and exact text within product; drop empty /
emoji-only / invalid-rating reviews; strip HTML/entities; redact PII
(emails, BD mobile numbers, URLs); heuristic language tag (bn/en/banglish/
mixed); word_count + is_descriptive flag; stratified train/val/test split
by rating (~80/10/10, seed=42). Short reviews are flagged, not deleted.

Usage:
    python3 clean_dataset.py
"""

from scrape_daraz_reviews import build

if __name__ == "__main__":
    build()
