from django import forms
from .models import Review

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']

    rating = forms.IntegerField(
        required=True, 
        min_value=1, 
        max_value=5, 
        widget=forms.Select(choices=[(i, i) for i in range(1, 6)]))
    comment = forms.CharField(
        widget=forms.Textarea(attrs={'rows': 4, 'placeholder': 'Write your review here...'}), 
        required=True
    )

    def clean_comment(self):
        comment = self.cleaned_data.get('comment')
        # Check if comment is just whitespace or empty
        if not comment.strip():  # this will return False for empty or whitespace-only comments
            raise forms.ValidationError("Please write a comment before submitting.")
        return comment
