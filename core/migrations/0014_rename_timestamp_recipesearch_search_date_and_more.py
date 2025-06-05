import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0013_remove_recipeinteraction_viewed_on_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RenameField(
            model_name='recipesearch',
            old_name='timestamp',
            new_name='search_date',
        ),
        migrations.RemoveField(
            model_name='recipesearch',
            name='search_term',
        ),
        migrations.AddField(
            model_name='recipesearch',
            name='dietary_preferences',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='recipesearch',
            name='dish_type',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AddField(
            model_name='recipesearch',
            name='favorited_by_user',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='recipesearch',
            name='title',
            field=models.CharField(blank=True, max_length=255, null=True),
        ),
        migrations.AlterField(
            model_name='recipesearch',
            name='user',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL),
        ),
    ]