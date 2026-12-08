import json
from pathlib import Path


def search_places(query, places):
    results = []

    for place in places:
        matched = []
        for keyword in place["keywords"]:
            if keyword in query:
                matched.append(keyword)

        if matched:
            results.append({
                "name": place["name"],
                "description": place["description"],
                "matched": matched,
            })

    results.sort(key=lambda result: len(result["matched"]), reverse=True)
    return results


if __name__ == "__main__":
    path = Path(__file__).with_name("places.json")
    with path.open(encoding="utf-8-sig") as file:
        places = json.load(file)

    query = input("어떤 장소를 찾고 있나요? ").strip()
    results = search_places(query, places)

    if not results:
        print("일치하는 장소를 찾지 못했어요.")

    for result in results:
        print(f"{result['name']} | {result['description']}")
        print(f"일치한 단어: {', '.join(result['matched'])}")