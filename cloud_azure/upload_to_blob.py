import os
from datetime import datetime
from azure.storage.blob import BlobServiceClient

LOCAL_FILE = os.path.join(os.path.dirname(__file__), "..", "raw_dvf.jsonl")
CONN_STR = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
CONTAINER_NAME = os.getenv("AZURE_CONTAINER_NAME") or os.getenv("AZURE_BLOB_CONTAINER", "bronze")


def upload_raw_to_azure():
    if not CONN_STR:
        raise ValueError("Variable AZURE_STORAGE_CONNECTION_STRING manquante dans l'environnement.")

    blob_service = BlobServiceClient.from_connection_string(CONN_STR)
    partition_date = datetime.utcnow().strftime("%Y/%m/%d")
    blob_path = f"dvf/{partition_date}/raw_dvf.jsonl"

    blob_client = blob_service.get_blob_client(container=CONTAINER_NAME, blob=blob_path)
    with open(LOCAL_FILE, "rb") as data:
        blob_client.upload_blob(data, overwrite=True)

    print(f"Fichier brut envoyé vers Azure Blob Storage : {CONTAINER_NAME}/{blob_path}")


if __name__ == "__main__":
    upload_raw_to_azure()