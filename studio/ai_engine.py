import os
import time
import requests
import io
from PIL import Image
from google import genai
from google.genai import types
from django.conf import settings
from .models import UserSettings

class AdFlowEngine:
    def __init__(self):
        db_key = UserSettings.get_api_key()
        env_key = settings.GEMINI_API_KEY
        self.api_key = db_key if db_key else env_key
        
        if not self.api_key:
            print("WARNING: No Gemini API Key found.")
            self.client = None
        else:
            self.client = genai.Client(api_key=self.api_key)

    def _check_client(self):
        if not self.client: raise ValueError("API Key is missing.")

    # ... (Keep _sanitize_image, _wait_for_video, generate_initial_image, edit_image_with_logo, generate_video_* methods exactly as they were) ...
    # To save space and ensure I don't break Veo 2, I am pasting the helper methods and the CHAT method below.
    # Please assume the Video/Image methods from the previous working response remain here unchanged.

    def _sanitize_image(self, image_bytes):
        try:
            image = Image.open(io.BytesIO(image_bytes))
            if image.mode in ('RGBA', 'LA'):
                background = Image.new('RGB', image.size, (255, 255, 255))
                background.paste(image, mask=image.split()[3])
                image = background
            elif image.mode != 'RGB':
                image = image.convert('RGB')
            output = io.BytesIO()
            image.save(output, format='JPEG', quality=95)
            return output.getvalue()
        except: return image_bytes

    def _wait_for_video(self, operation):
        while not operation.done:
            time.sleep(10)
            operation = self.client.operations.get(operation)
        if operation.result and operation.result.generated_videos:
            vid_obj = operation.result.generated_videos[0]
            if not vid_obj.video.uri: raise ValueError("No URI")
            fetch_url = f"{vid_obj.video.uri}&key={self.api_key}"
            response = requests.get(fetch_url, stream=True)
            if response.status_code == 200: return response.content
        raise ValueError("Video generation failed.")

    # --- RE-INCLUDED VIDEO METHODS TO ENSURE FILE COMPLETENESS ---
    def generate_initial_image(self, prompt, model_id, aspect_ratio="9:16", reference_image_bytes=None):
        self._check_client()
        result = self.client.models.generate_images(
            model=model_id, prompt=prompt,
            config=types.GenerateImagesConfig(number_of_images=1, output_mime_type="image/jpeg", aspect_ratio=aspect_ratio),
        )
        if result.generated_images: return result.generated_images[0].image.image_bytes
        return None

    def edit_image_with_logo(self, bg_bytes, logo_bytes, prompt, model_id, aspect_ratio="9:16"):
        self._check_client()
        clean_bg = self._sanitize_image(bg_bytes)
        clean_logo = self._sanitize_image(logo_bytes)
        contents = [types.Content(role="user", parts=[
            types.Part.from_text(text=prompt), types.Part.from_bytes(data=clean_bg, mime_type="image/jpeg"), types.Part.from_bytes(data=clean_logo, mime_type="image/jpeg")
        ])]
        for chunk in self.client.models.generate_content_stream(
            model=model_id, contents=contents, 
            config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"], image_config=types.ImageConfig(aspect_ratio=aspect_ratio))
        ):
            if chunk.candidates and chunk.candidates[0].content.parts:
                for part in chunk.candidates[0].content.parts:
                    if part.inline_data and part.inline_data.data: return part.inline_data.data
        return None

    def generate_video_multimodal(self, prompt, model_id, duration, aspect_ratio="9:16", start_image_bytes=None, end_image_bytes=None):
        self._check_client()
        video_config = types.GenerateVideosConfig(
            aspect_ratio=aspect_ratio, number_of_videos=1, duration_seconds=int(duration),
            resolution="720p" if "3.1" in model_id else None
        )
        if end_image_bytes:
            video_config.last_frame = types.Image(image_bytes=self._sanitize_image(end_image_bytes), mime_type="image/jpeg")
        
        if start_image_bytes:
            op = self.client.models.generate_videos(
                model=model_id, prompt=prompt, image=types.Image(image_bytes=self._sanitize_image(start_image_bytes), mime_type="image/jpeg"), config=video_config
            )
        else:
            op = self.client.models.generate_videos(model=model_id, prompt=prompt, config=video_config)
        return self._wait_for_video(op)

    def generate_video_frames(self, prompt, start_bytes, model_id, end_bytes=None, aspect_ratio="9:16"):
        return self.generate_video_multimodal(prompt, model_id, 5, aspect_ratio, start_bytes, end_bytes) # Wrapper

    def generate_video_references(self, prompt, ref_bytes_list, model_id, duration, aspect_ratio="9:16"):
        self._check_client()
        if "2.0" in model_id: return self.generate_video_multimodal(prompt, model_id, duration, aspect_ratio, start_image_bytes=ref_bytes_list[0])
        
        formatted_refs = [types.VideoGenerationReferenceImage(
            image=types.Image(image_bytes=self._sanitize_image(b), mime_type="image/jpeg"),
            reference_type=types.VideoGenerationReferenceType.ASSET
        ) for b in ref_bytes_list]

        op = self.client.models.generate_videos(
            model=model_id, prompt=prompt,
            config=types.GenerateVideosConfig(
                aspect_ratio=aspect_ratio, number_of_videos=1, duration_seconds=max(4, min(int(duration), 8)), 
                resolution="720p", reference_images=formatted_refs
            )
        )
        return self._wait_for_video(op)

    # --- UPDATED CHAT LOGIC ---
    def chat_generate(self, history, model_id, media_files=None):
        """
        Multimodal Chat with System Instructions.
        media_files: List of {'mime_type': str, 'data': bytes}
        """
        self._check_client()
        
        # 1. THE PLAYBOOK (System Instruction)
        marketing_playbook = """
        ROLE: You are an Expert Social Media Strategist and Copywriter.
        OBJECTIVE: Create viral, high-converting content for Instagram, TikTok, Facebook, and Threads.
        
        GUIDELINES:
        - Chat with the user to refine ideas, but IF asked for a post, output the FULL FINAL COPY.
        - Analyze any images/videos provided to match the vibe.
        
        PLATFORM PLAYBOOK:
        1. INSTAGRAM: Visual-first. Use line breaks. Hook in line 1. 30 hashtags (mix of niche & broad). Call to Action (CTA) is vital.
        2. TIKTOK: Trends & Sounds. Short, punchy caption. Describe visual hook. Hashtags #fyp #viral + niche.
        3. FACEBOOK: Community focus. Storytelling works best. Ask questions to drive comments. Fewer hashtags (3-5).
        4. THREADS: Conversational, witty, or controversial. Start a discussion. No hashtags usually, or just 1.
        
        OUTPUT FORMAT:
        [Platform Name]
        [Caption with Emojis]
        [Hashtags]
        """

        # 2. Build History
        contents = []
        for msg in history:
            contents.append(types.Content(
                role=msg['role'],
                parts=[types.Part.from_text(text=msg['text'])]
            ))

        # 3. Add New User Message with Media (if any)
        # We assume the last message in 'history' was the user's text, 
        # BUT since we are stateless, we usually append the new message here.
        # However, the view passes the *entire* history including the new message.
        # We need to find the LAST user message and inject the media into it.
        
        if media_files and len(contents) > 0:
            last_msg = contents[-1]
            if last_msg.role == 'user':
                # Append media parts to the last text message
                for media in media_files:
                    last_msg.parts.append(types.Part.from_bytes(
                        data=media['data'], 
                        mime_type=media['mime_type']
                    ))

        # 4. Generate
        response = self.client.models.generate_content(
            model=model_id,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=marketing_playbook,
                thinking_config={"thinking_budget": 1024}
            )
        )
        return response.text