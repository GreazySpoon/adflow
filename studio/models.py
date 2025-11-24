from django.db import models
from django.db.models import Sum
import uuid

class UserSettings(models.Model):
    gemini_api_key = models.CharField(max_length=255, blank=True)
    
    def save(self, *args, **kwargs):
        if not self.pk and UserSettings.objects.exists(): return
        super(UserSettings, self).save(*args, **kwargs)

    @classmethod
    def get_api_key(cls):
        obj = cls.objects.first()
        return obj.gemini_api_key if obj else None

class AIModel(models.Model):
    MODEL_TYPES = [
        ('IMAGE', 'Image Generation'),
        ('EDIT', 'Image Editing'),
        ('VIDEO', 'Video Generation'),
        ('TEXT', 'Text/Logic'),
    ]
    PRICING_UNITS = [
        ('PER_IMAGE', 'Per Image'),
        ('PER_SECOND', 'Per Second'),
        ('PER_TOKEN', 'Per 1M Tokens'),
        ('HYBRID_IMG', 'Input Image + Output Image'), 
    ]
    
    name = models.CharField(max_length=100)
    api_identifier = models.CharField(max_length=100)
    model_type = models.CharField(max_length=10, choices=MODEL_TYPES)
    
    pricing_unit = models.CharField(max_length=20, choices=PRICING_UNITS, default='PER_IMAGE')
    input_cost = models.DecimalField(max_digits=10, decimal_places=5, default=0.00000)
    output_cost = models.DecimalField(max_digits=10, decimal_places=5, default=0.00000)
    
    is_default = models.BooleanField(default=False)

    def delete(self, *args, **kwargs):
        if self.is_default: raise ValueError("Cannot delete default model.")
        super(AIModel, self).delete(*args, **kwargs)

    def __str__(self):
        return f"{self.name}"

class Project(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    concept_prompt = models.TextField(blank=True)
    brand_logo = models.ImageField(upload_to='uploads/logos/', blank=True, null=True)
    aspect_ratio = models.CharField(max_length=10, default="9:16", choices=[("9:16", "9:16"), ("16:9", "16:9")])
    status = models.CharField(max_length=20, default='active', choices=[('active', 'Active'), ('completed', 'Completed')])
    thumbnail_url = models.CharField(max_length=500, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total_cost(self):
        c1 = self.assets.aggregate(Sum('cost'))['cost__sum'] or 0
        c2 = self.videos.aggregate(Sum('cost'))['cost__sum'] or 0
        c3 = self.posts.aggregate(Sum('cost'))['cost__sum'] or 0
        return round(c1 + c2 + c3, 4)

class GeneratedAsset(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='assets')
    image_file = models.ImageField(upload_to='generated/images/')
    prompt_used = models.TextField(blank=True)
    model_used = models.ForeignKey(AIModel, on_delete=models.SET_NULL, null=True, blank=True)
    # Added REFERENCE type for user uploads in video phase
    asset_type = models.CharField(max_length=20, choices=[('INITIAL', 'Initial'), ('BRANDED', 'Branded'), ('REFERENCE', 'Reference Upload')])
    cost = models.DecimalField(max_digits=10, decimal_places=5, default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

class GeneratedVideo(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='videos')
    video_file = models.FileField(upload_to='generated/videos/')
    source_image = models.ForeignKey(GeneratedAsset, on_delete=models.SET_NULL, null=True, blank=True)
    prompt_used = models.TextField()
    model_used = models.ForeignKey(AIModel, on_delete=models.SET_NULL, null=True)
    duration_seconds = models.IntegerField(default=5)
    cost = models.DecimalField(max_digits=10, decimal_places=5, default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

class MarketingPost(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='posts')
    caption = models.TextField()
    hashtags = models.TextField()
    model_used = models.ForeignKey(AIModel, on_delete=models.SET_NULL, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=5, default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

class ChatMessage(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='chat_history')
    role = models.CharField(max_length=10, choices=[('user', 'User'), ('model', 'AI')])
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)