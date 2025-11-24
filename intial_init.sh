#!/bin/bash
# reset_pricing.sh

echo "Resetting AI Models and Enforcing Strict Pricing..."

python3 manage.py shell <<EOF
from studio.models import AIModel

# 1. Clear Existing Defaults
# We delete all default models to ensure no duplicates or old pricing remains.
AIModel.objects.filter(is_default=True).delete()

# 2. Define Data
# Format: (Display Name, API_ID, Model Type, Pricing Unit, Input Cost, Output Cost)
models_data = [
    # --- IMAGE GENERATION ---
    # Input is included/free. Output is per image.
    ("Imagen 4.0 Ultra", "models/imagen-4.0-ultra-generate-001", "IMAGE", "PER_IMAGE", 0.00, 0.06),
    ("Imagen 4.0 Fast", "models/imagen-4.0-fast-generate-001", "IMAGE", "PER_IMAGE", 0.00, 0.02),
    
    # --- IMAGE EDITING ---
    # "Nano Banana": $0.30 per input image + $0.039 per output image.
    ("Gemini 2.5 Flash Image", "gemini-2.5-flash-image", "EDIT", "HYBRID_IMG", 0.30, 0.039),
    
    # --- VIDEO GENERATION ---
    # Veo 2.0: $0.35 per second.
    ("Veo 2.0", "veo-2.0-generate-001", "VIDEO", "PER_SECOND", 0.00, 0.35),
    # Veo 3.1: $0.40 per second.
    ("Veo 3.1 (Preview)", "veo-3.1-generate-preview", "VIDEO", "PER_SECOND", 0.00, 0.40),
    
    # --- TEXT / LOGIC ---
    # Flash Lite: $0.10 Input / $0.40 Output (per 1M tokens).
    ("Gemini Flash Lite", "gemini-flash-lite-latest", "TEXT", "PER_TOKEN", 0.10, 0.40)
]

# 3. Insert Data
for name, ident, mtype, unit, in_c, out_c in models_data:
    AIModel.objects.create(
        name=name, 
        api_identifier=ident, 
        model_type=mtype, 
        is_default=True, 
        pricing_unit=unit,
        input_cost=in_c, 
        output_cost=out_c
    )

print(f"SUCCESS: {len(models_data)} Models configured with strict pricing.")
EOF