from typing import List, Dict, Any
from rapidfuzz import fuzz
from collections import defaultdict

SIMILARITY_THRESHOLD = 78  # عنوان‌ها با این آستانه یا بالاتر یکسان در نظر گرفته می‌شوند

def cluster_items_by_title(items: List[Dict[str, Any]], threshold: int = SIMILARITY_THRESHOLD):
    clusters = []
    used = [False] * len(items)
    for i, it in enumerate(items):
        if used[i]:
            continue
        cluster = [it]
        used[i] = True
        for j in range(i + 1, len(items)):
            if used[j]:
                continue
            score = fuzz.token_set_ratio(it.get("title",""), items[j].get("title",""))
            if score >= threshold:
                cluster.append(items[j])
                used[j] = True
        clusters.append(cluster)
    return clusters

def choose_most_complete(cluster: List[Dict[str, Any]]) -> Dict[str, Any]:
    best = max(cluster, key=lambda x: len(x.get("content") or x.get("summary") or x.get("title") or ""))
    return best

def cluster_and_pick(items: List[Dict[str, Any]]):
    clusters = cluster_items_by_title(items)
    results = []
    for c in clusters:
        main = choose_most_complete(c)
        results.append({
            "cluster": c,
            "chosen": main
        })
    return results