from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('gallery/', views.global_gallery, name='global_gallery'),
    path('create/', views.editor_wizard, name='editor_new'),
    path('project/<uuid:project_id>/', views.project_console, name='project_console'),
    path('settings/', views.settings_view, name='settings'),
    
    path('model/update/', views.update_model, name='update_model'),
    path('model/delete/<int:model_id>/', views.delete_model, name='delete_model'),
    path('project/delete/<uuid:project_id>/', views.delete_project, name='delete_project'),

    path('api/concept/', views.api_generate_concept, name='api_concept'),
    path('api/upload-logo/', views.api_upload_logo, name='api_upload_logo'),
    path('api/upload-asset/', views.api_upload_asset, name='api_upload_asset'),
    path('api/blend/', views.api_blend_logo, name='api_blend'),
    
    # FIXED: Name matches template now
    path('api/video/', views.api_generate_video, name='api_generate_video'),
    
    path('api/chat/', views.api_chat, name='api_chat'),
]