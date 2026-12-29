import os
from tenant_manager import get_tenant_paths
from update_index_cron import update_tenant_index

tenant_id = "tenant001"
paths = get_tenant_paths(tenant_id)
doc_dir = paths["documents"]

files_to_remove = ["p11.pdf", "p12.pdf", "p13.pdf", "p16.pdf"]

for file in files_to_remove:
    path = os.path.join(doc_dir, file)
    if os.path.exists(path):
        os.remove(path)
        print(f"Removed {file} from disk")

print("Updating index...")
update_tenant_index(tenant_id)
print("Done.")
