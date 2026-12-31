from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0016_alter_recipeinteraction_time_spent')]
    operations = [migrations.AddField(model_name='recipe', name='spoonacular_id',
                                      field=models.PositiveBigIntegerField(blank=True, null=True, unique=True))]
