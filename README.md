# AdFlow AI Studio

AdFlow AI is a Django-based creative studio that leverages Google's latest Generative AI models (Veo 2.0/3.1, Imagen 4.0, Gemini 2.5) to generate marketing campaigns, images, and videos.

## Features

*   **Concept Generation:** Text-to-Image using Imagen 4.0 Ultra/Fast.
*   **Branding:** Multimodal image editing to blend logos using Gemini 2.5 Flash.
*   **Video Production:**
    *   Text-to-Video (Veo 2.0/3.1)
    *   Image-to-Video (Start/End Frames)
    *   Reference-to-Video (Style Transfer with Veo 3.1)
*   **Copywriting:** Multimodal Chat interface for generating captions and hashtags.
*   **Project Management:** Dashboard, Gallery, and Cost Tracking.

## Prerequisites

*   Python 3.12+
*   Google Gemini API Key

## Local Setup

1.  **Clone the repository:**
    ```bash
    git clone <your-repo-url>
    cd adflow
    ```

2.  **Create Virtual Environment:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows: venv\Scripts\activate
    ```

3.  **Install Dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Environment Variables:**
    Create a `.env` file in the root directory:
    ```text
    GEMINI_API_KEY=your_api_key_here
    ```

5.  **Initialize Database & Models:**
    ```bash
    python manage.py migrate
    # Run the initialization script to set up Model Pricing
    ./initial_init.sh  # Or run the python script inside it manually
    ```

6.  **Run Server:**
    ```bash
    python manage.py runserver
    ```

## Docker Setup

1.  **Build the Image:**
    ```bash
    docker build -t adflow-ai .
    ```

2.  **Run the Container:**
    ```bash
    docker run -d -p 8000:8000 \
      -v $(pwd)/media:/app/media \
      -v $(pwd)/db.sqlite3:/app/db.sqlite3 \
      --env-file .env \
      adflow-ai
    ```

## Supported Models

*   **Video:** Veo 2.0, Veo 3.1 (Preview)
*   **Image:** Imagen 4.0 Ultra, Imagen 4.0 Fast
*   **Edit:** Gemini 2.5 Flash Image
*   **Text:** Gemini Flash Lite