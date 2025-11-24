#!/bin/bash
# reset_models.sh
# Wipes all models from the database

echo "Wiping Model Registry..."

python3 manage.py shell <<EOF
from studio.models import AIModel
count = AIModel.objects.all().count()
AIModel.objects.all().delete()
print(f"Deleted {count} models.")
EOF