
from datasets import load_dataset

def main():
    print("Loading QASPER dataset...")

    dataset = load_dataset(
        "allenai/qasper",
        revision="refs/convert/parquet"
    )

    print("\nAvailable dataset splits:")
    print(dataset)

    example = dataset["train"][0]

    print("\nFirst paper:")
    print("Paper ID:", example.get("id"))
    print("Title:", example.get("title"))

    print("\nAvailable fields:")
    for key, value in example.items():
        print(f"{key}: {type(value).__name__}")

    print("\nQuestions structure:")
    qa = example.get("qas", {})
    print("QA keys:", list(qa.keys()) if isinstance(qa, dict) else type(qa))

if __name__ == "__main__":
    main()
