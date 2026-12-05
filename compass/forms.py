from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from .models import (
    CareerPath,
    CareerSkill,
    FeedbackSurvey,
    LearningResource,
    QuizChoice,
    QuizQuestion,
)


class CareerPathForm(forms.ModelForm):
    class Meta:
        model = CareerPath
        fields = ["name", "description", "job_roles"]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Coding"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Describe the career path and typical focus areas...",
                }
            ),
            "job_roles": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 2,
                    "placeholder": "Comma-separated roles, e.g., Backend Developer, Full-Stack Engineer",
                }
            ),
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = CareerPath.objects.filter(name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError(
                "A career path with this name already exists."
            )
        return name


class QuizQuestionForm(forms.ModelForm):
    class Meta:
        model = QuizQuestion
        fields = ["text", "order", "is_active"]
        widgets = {
            "text": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Enter the quiz question...",
                }
            ),
            "order": forms.NumberInput(
                attrs={"class": "form-control", "min": 0}
            ),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_text(self):
        return self.cleaned_data["text"].strip()


class QuizChoiceForm(forms.ModelForm):
    class Meta:
        model = QuizChoice
        fields = ["text", "career_path"]
        widgets = {
            "text": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Choice option text...",
                }
            ),
            "career_path": forms.Select(attrs={"class": "form-select"}),
        }

    def clean_text(self):
        return self.cleaned_data["text"].strip()


class BaseQuizChoiceFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        active_choices = 0
        seen_texts = set()
        for form in self.forms:
            if self.can_delete and self._should_delete_form(form):
                continue
            text = form.cleaned_data.get("text") if form.cleaned_data else None
            if text:
                key = text.lower()
                if key in seen_texts:
                    raise forms.ValidationError(
                        "Answer choices for a question must be unique."
                    )
                seen_texts.add(key)
                active_choices += 1

        if active_choices < 2:
            raise forms.ValidationError(
                "Each question must have at least 2 answer choices."
            )

def get_choice_formset_class(extra=4):
    return inlineformset_factory(
        QuizQuestion,
        QuizChoice,
        form=QuizChoiceForm,
        formset=BaseQuizChoiceFormSet,
        extra=extra,
        can_delete=True,
    )





QuizChoiceCreateFormSet = get_choice_formset_class(extra=4)
QuizChoiceEditFormSet = get_choice_formset_class(extra=1)


class QuizTakeForm(forms.Form):
    def __init__(self, *args, questions=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.questions = list(questions or [])
        for question in self.questions:
            choices = [
                (str(choice.pk), choice.text)
                for choice in question.choices.all()
            ]
            self.fields[f"question_{question.pk}"] = forms.ChoiceField(
                label=question.text,
                choices=choices,
                widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
                required=True,
                error_messages={
                    "required": "Please select an answer for this question."
                },
            )

    def get_selected_pairs(self):
        choice_ids = [
            int(self.cleaned_data[f"question_{q.pk}"])
            for q in self.questions
        ]
        choices_by_id = QuizChoice.objects.select_related(
            "career_path", "question"
        ).in_bulk(choice_ids)
        return [
            (q, choices_by_id[int(self.cleaned_data[f"question_{q.pk}"])])
            for q in self.questions
        ]


def calculate_career_breakdown(selected_choices):
    careers = list(CareerPath.objects.order_by("name"))
    if not selected_choices or not careers:
        return None, []

    counts = {career.pk: 0 for career in careers}
    for choice in selected_choices:
        if choice.career_path_id in counts:
            counts[choice.career_path_id] += 1

    total = len(selected_choices)
    ranked = sorted(
        careers,
        key=lambda career: (-counts[career.pk], career.name),
    )
    breakdown = [
        {
            "career": career,
            "count": counts[career.pk],
            "percentage": round((counts[career.pk] / total) * 100, 1),
        }
        for career in ranked
    ]
    return ranked[0], breakdown


SKILL_LEVEL_CHOICES = [
    ("1", "1 - Beginner"),
    ("2", "2 - Basic"),
    ("3", "3 - Intermediate"),
    ("4", "4 - Proficient"),
    ("5", "5 - Advanced"),
]


class SkillAssessmentForm(forms.Form):
    def __init__(self, *args, skills=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.skills = list(skills or [])
        for skill in self.skills:
            self.fields[f"skill_{skill.pk}"] = forms.ChoiceField(
                label=skill.name,
                help_text=skill.description,
                choices=SKILL_LEVEL_CHOICES,
                widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
                required=True,
                error_messages={
                    "required": "Please rate your proficiency for this skill."
                },
            )

    def get_skill_ratings(self):
        return [
            (skill, int(self.cleaned_data[f"skill_{skill.pk}"]))
            for skill in self.skills
        ]


RATING_CHOICES = [
    (5, "5 - Excellent"),
    (4, "4 - Good"),
    (3, "3 - Neutral"),
    (2, "2 - Fair"),
    (1, "1 - Poor"),
]


class FeedbackSurveyForm(forms.ModelForm):
    overall_rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Overall satisfaction",
    )
    quiz_helpfulness = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Quiz & career guidance helpfulness",
    )
    ease_of_use = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
        label="Ease of use",
    )

    class Meta:
        model = FeedbackSurvey
        fields = ["overall_rating", "quiz_helpfulness", "ease_of_use", "comments"]
        widgets = {
            "comments": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Share any suggestions or comments (optional)...",
                }
            ),
        }

    def clean_comments(self):
        return self.cleaned_data.get("comments", "").strip()

class UniqueValueInlineFormSet(BaseInlineFormSet):
    """Inline formset that rejects duplicate values (case-insensitive) within a career path."""

    unique_field = "name"
    unique_message = "Duplicate entries are not allowed."

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        seen = set()

        # Include existing database items for this CareerPath that are not being edited or deleted
        if self.instance and self.instance.pk:
            submitted_pks = set()
            for form in self.forms:
                data = getattr(form, "cleaned_data", None) or {}
                obj = data.get("id") or getattr(form, "instance", None)
                if obj and getattr(obj, "pk", None):
                    submitted_pks.add(obj.pk)

            qs = self.get_queryset().exclude(pk__in=submitted_pks)
            for raw_val in qs.values_list(self.unique_field, flat=True):
                norm = str(raw_val or "").strip().lower()
                if norm:
                    seen.add(norm)

        # Check submitted (non-deleted) forms in this formset
        for form in self.forms:
            data = getattr(form, "cleaned_data", None)
            if not data or data.get("DELETE"):
                continue
            value = str(data.get(self.unique_field) or "").strip().lower()
            if not value:
                continue
            if value in seen:
                raise forms.ValidationError(self.unique_message)
            seen.add(value)


class SkillInlineFormSet(UniqueValueInlineFormSet):
    unique_field = "name"
    unique_message = "Each skill name must be unique within a career path."


class ResourceInlineFormSet(UniqueValueInlineFormSet):
    unique_field = "url"
    unique_message = "Each learning resource link must be unique within a career path."


class CareerSkillForm(forms.ModelForm):
    class Meta:
        model = CareerSkill
        fields = ["name", "description", "target_level"]
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., Git and version control"}
            ),
            "description": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "Short description (optional)"}
            ),
            "target_level": forms.NumberInput(
                attrs={"class": "form-control", "min": 1, "max": 5}
            ),
        }

    def clean_name(self):
        return self.cleaned_data["name"].strip()


class LearningResourceForm(forms.ModelForm):
    class Meta:
        model = LearningResource
        fields = ["title", "url", "resource_type", "is_free"]
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g., freeCodeCamp"}
            ),
            "url": forms.URLInput(
                attrs={"class": "form-control", "placeholder": "https://..."}
            ),
            "resource_type": forms.Select(attrs={"class": "form-select"}),
            "is_free": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def clean_title(self):
        return self.cleaned_data["title"].strip()


CareerSkillFormSet = inlineformset_factory(
    CareerPath,
    CareerSkill,
    form=CareerSkillForm,
    formset=SkillInlineFormSet,
    extra=2,
    can_delete=True,
)

LearningResourceFormSet = inlineformset_factory(
    CareerPath,
    LearningResource,
    form=LearningResourceForm,
    formset=ResourceInlineFormSet,
    extra=2,
    can_delete=True,
)