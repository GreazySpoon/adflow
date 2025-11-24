import json
import uuid
import os
import traceback
import mimetypes
from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from django.core.files.base import ContentFile

from .models import Project, GeneratedAsset, GeneratedVideo, MarketingPost, ChatMessage, AIModel, UserSettings
from .ai_engine import AdFlowEngine

# ... (Keep dashboard, global_gallery, settings_view, editor_wizard, project_console, delete_*, update_model) ...
# Assuming these standard views are unchanged from previous correct version.
# I will paste the full file content for safety.

def dashboard(request):
    projects = Project.objects.all().order_by('-updated_at')
    return render(request, 'studio/dashboard.html', {'projects': projects})

def global_gallery(request):
    assets = GeneratedAsset.objects.exclude(image_file='').order_by('-created_at')
    videos = GeneratedVideo.objects.exclude(video_file='').order_by('-created_at')
    total_spend = sum(p.total_cost for p in Project.objects.all())
    return render(request, 'studio/gallery_global.html', {'assets': assets, 'videos': videos, 'total_spend': total_spend})

def settings_view(request):
    settings_obj, _ = UserSettings.objects.get_or_create(pk=1)
    models = AIModel.objects.all().order_by('model_type', '-is_default', 'name')
    if request.method == "POST":
        if 'api_key' in request.POST:
            settings_obj.gemini_api_key = request.POST.get('api_key')
            settings_obj.save()
        if 'new_model_name' in request.POST:
            try:
                AIModel.objects.create(
                    name=request.POST.get('new_model_name'),
                    api_identifier=request.POST.get('new_model_id'),
                    model_type=request.POST.get('new_model_type'),
                    input_cost=request.POST.get('new_model_input_cost', 0),
                    output_cost=request.POST.get('new_model_output_cost', 0),
                    is_default=False
                )
            except: pass
        return redirect('settings')
    return render(request, 'studio/settings.html', {'settings': settings_obj, 'models': models})

@ensure_csrf_cookie
def editor_wizard(request):
    model_data = {'images': AIModel.objects.filter(model_type='IMAGE')}
    return render(request, 'studio/editor.html', {'models': model_data})

@ensure_csrf_cookie
def project_console(request, project_id):
    project = get_object_or_404(Project, id=project_id)
    concepts = project.assets.filter(asset_type='INITIAL').exclude(image_file='').order_by('-created_at')
    brandings = project.assets.filter(asset_type='BRANDED').exclude(image_file='').order_by('-created_at')
    references = project.assets.filter(asset_type='REFERENCE').exclude(image_file='').order_by('-created_at')
    videos = project.videos.exclude(video_file='').order_by('-created_at')
    chat_history = project.chat_history.all().order_by('created_at')
    
    model_data = {
        'images': AIModel.objects.filter(model_type='IMAGE'),
        'edits': AIModel.objects.filter(model_type='EDIT'),
        'videos': AIModel.objects.filter(model_type='VIDEO'),
        'texts': AIModel.objects.filter(model_type='TEXT'),
    }
    return render(request, 'studio/project_console.html', {
        'project': project, 'concepts': concepts, 'brandings': brandings, 'references': references,
        'videos': videos, 'chat_history': chat_history, 'models': model_data
    })

# --- APIS ---

@require_POST
def api_generate_concept(request):
    try:
        pid = request.POST.get('project_id')
        prompt = request.POST.get('prompt')
        name = request.POST.get('name', 'Untitled')
        ar = request.POST.get('aspect_ratio', '9:16')
        model_id = request.POST.get('model_db_id')
        ref_file = request.FILES.get('reference_image')
        ref_bytes = ref_file.read() if ref_file else None

        if pid and pid != 'null':
            project = Project.objects.get(id=pid)
            project.concept_prompt = prompt
            project.save()
        else:
            project = Project.objects.create(name=name, concept_prompt=prompt, aspect_ratio=ar)

        model = AIModel.objects.get(id=model_id)
        cost = model.output_cost 
        if model.pricing_unit == 'HYBRID_IMG':
            ic = 1 if ref_bytes else 0
            cost = (Decimal(ic) * model.input_cost) + model.output_cost

        engine = AdFlowEngine()
        img_bytes = engine.generate_initial_image(prompt, model.api_identifier, aspect_ratio=ar, reference_image_bytes=ref_bytes)
        
        if not img_bytes: return JsonResponse({'error': 'Failed'}, status=500)

        asset = GeneratedAsset.objects.create(project=project, prompt_used=prompt, model_used=model, asset_type='INITIAL', cost=cost)
        asset.image_file.save(f"{project.id}_concept_{uuid.uuid4().hex[:4]}.jpg", ContentFile(img_bytes))
        project.thumbnail_url = asset.image_file.url
        project.save()
        return JsonResponse({'status': 'success', 'project_id': str(project.id), 'image_url': asset.image_file.url})
    except Exception as e: return JsonResponse({'error': str(e)}, status=500)

@require_POST
def api_upload_logo(request):
    try:
        pid = request.POST.get('project_id')
        logo = request.FILES.get('logo')
        p = Project.objects.get(id=pid)
        p.brand_logo = logo
        p.save()
        return JsonResponse({'status': 'success', 'url': p.brand_logo.url})
    except Exception as e: return JsonResponse({'error': str(e)}, status=500)

@require_POST
def api_upload_asset(request):
    try:
        pid = request.POST.get('project_id')
        file = request.FILES.get('file')
        p = Project.objects.get(id=pid)
        asset = GeneratedAsset.objects.create(project=p, prompt_used="User Upload", asset_type='REFERENCE', cost=0.0)
        asset.image_file.save(file.name, file)
        return JsonResponse({'status': 'success', 'asset_id': asset.id, 'image_url': asset.image_file.url})
    except Exception as e: return JsonResponse({'error': str(e)}, status=500)

@require_POST
def api_blend_logo(request):
    try:
        data = json.loads(request.body)
        p = Project.objects.get(id=data['project_id'])
        asset = GeneratedAsset.objects.get(id=data['asset_id'])
        prompt = data.get('position')
        model = AIModel.objects.get(id=data.get('model_db_id'))
        with open(asset.image_file.path, 'rb') as f: bg = f.read()
        with open(p.brand_logo.path, 'rb') as f: logo = f.read()
        cost = (Decimal(2) * model.input_cost) + model.output_cost
        engine = AdFlowEngine()
        res = engine.edit_image_with_logo(bg, logo, prompt, model.api_identifier, aspect_ratio=p.aspect_ratio)
        new_asset = GeneratedAsset.objects.create(project=p, prompt_used=prompt, model_used=model, asset_type='BRANDED', cost=cost)
        new_asset.image_file.save(f"{p.id}_branded_{uuid.uuid4().hex[:4]}.jpg", ContentFile(res))
        p.thumbnail_url = new_asset.image_file.url
        p.save()
        return JsonResponse({'status': 'success', 'image_url': new_asset.image_file.url, 'asset_id': new_asset.id})
    except Exception as e: return JsonResponse({'error': str(e)}, status=500)

@require_POST
def api_generate_video(request):
    try:
        pid = request.POST.get('project_id')
        mode = request.POST.get('mode')
        prompt = request.POST.get('prompt')
        duration = int(request.POST.get('duration', 5))
        model_id = request.POST.get('model_db_id')
        asset_id = request.POST.get('asset_id')
        p = Project.objects.get(id=pid)
        model = AIModel.objects.get(id=model_id)
        engine = AdFlowEngine()
        vid_bytes = None
        
        if mode == 'text':
            if asset_id and asset_id != 'undefined' and asset_id != '':
                asset = GeneratedAsset.objects.get(id=asset_id)
                with open(asset.image_file.path, 'rb') as f: start_bytes = f.read()
                vid_bytes = engine.generate_video_multimodal(prompt, model.api_identifier, duration, p.aspect_ratio, start_image_bytes=start_bytes)
            else:
                vid_bytes = engine.generate_video_multimodal(prompt, model.api_identifier, duration, p.aspect_ratio)
        elif mode == 'frames':
            start_id = request.POST.get('start_asset_id')
            if not start_id: return JsonResponse({'error': 'Start frame required'}, status=400)
            start_asset = GeneratedAsset.objects.get(id=start_id)
            with open(start_asset.image_file.path, 'rb') as f: start_bytes = f.read()
            end_id = request.POST.get('end_asset_id')
            end_bytes = None
            if end_id:
                end_asset = GeneratedAsset.objects.get(id=end_id)
                with open(end_asset.image_file.path, 'rb') as f: end_bytes = f.read()
            vid_bytes = engine.generate_video_frames(prompt, start_bytes, model.api_identifier, end_bytes, p.aspect_ratio)
        elif mode == 'reference':
            ref_ids = request.POST.getlist('ref_asset_ids[]') 
            if not ref_ids: return JsonResponse({'error': 'No reference images selected'}, status=400)
            ref_bytes_list = []
            for rid in ref_ids:
                a = GeneratedAsset.objects.get(id=rid)
                with open(a.image_file.path, 'rb') as f: ref_bytes_list.append(f.read())
            vid_bytes = engine.generate_video_references(prompt, ref_bytes_list, model.api_identifier, duration, p.aspect_ratio)

        if not vid_bytes: return JsonResponse({'error': 'Video Gen Failed'}, status=500)
        cost = model.output_cost * Decimal(duration)
        video = GeneratedVideo.objects.create(project=p, prompt_used=prompt, model_used=model, duration_seconds=duration, cost=cost)
        video.video_file.save(f"{p.id}_video_{uuid.uuid4().hex[:4]}.mp4", ContentFile(vid_bytes))
        return JsonResponse({'status': 'success', 'video_url': video.video_file.url})
    except Exception as e: return JsonResponse({'error': str(e)}, status=500)

@require_POST
def api_chat(request):
    try:
        data = json.loads(request.body)
        pid = data.get('project_id')
        user_text = data.get('text')
        model_id = data.get('model_db_id')
        asset_ids = data.get('asset_ids', []) # List of attached assets
        
        p = Project.objects.get(id=pid)
        model = AIModel.objects.get(id=model_id)
        
        # 1. Save User Message
        ChatMessage.objects.create(project=p, role='user', text=user_text)
        
        # 2. Prepare History
        history = [{'role': m.role, 'text': m.text} for m in p.chat_history.all()]
        
        # 3. Prepare Media Files
        media_files = []
        for aid in asset_ids:
            try:
                asset = GeneratedAsset.objects.get(id=aid)
                with open(asset.image_file.path, 'rb') as f:
                    media_files.append({
                        'data': f.read(),
                        'mime_type': mimetypes.guess_type(asset.image_file.path)[0] or 'image/jpeg'
                    })
            except: pass

        # 4. Generate
        engine = AdFlowEngine()
        ai_text = engine.chat_generate(history, model.api_identifier, media_files=media_files)
        
        # 5. Save AI Response
        ChatMessage.objects.create(project=p, role='model', text=ai_text)
        
        # Cost calc (Input cost per image + output token cost)
        est_cost = (model.input_cost * len(media_files)) + (model.output_cost / Decimal(1000))
        MarketingPost.objects.create(project=p, caption=ai_text, model_used=model, cost=est_cost)
        
        return JsonResponse({'status': 'success', 'response': ai_text})
    except Exception as e: 
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

def delete_project(request, project_id):
    Project.objects.filter(id=project_id).delete()
    return redirect('dashboard')
def delete_model(request, model_id):
    m = get_object_or_404(AIModel, id=model_id)
    if not m.is_default: m.delete()
    return redirect('settings')
@require_POST
def update_model(request):
    m = get_object_or_404(AIModel, id=request.POST.get('model_id'))
    m.name = request.POST.get('name')
    m.api_identifier = request.POST.get('api_id')
    m.input_cost = request.POST.get('input_cost', 0)
    m.output_cost = request.POST.get('output_cost', 0)
    m.save()
    return redirect('settings')