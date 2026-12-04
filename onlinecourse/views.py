from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .models import Course, Enrollment, Question, Choice, Submission


def course_list(request):
    courses = Course.objects.select_related("instructor").all()
    return render(request, "onlinecourse/course_list.html", {"courses": courses})


def course_details(request, course_id):
    course = get_object_or_404(Course.objects.prefetch_related("lessons"), pk=course_id)
    return render(request, "onlinecourse/course_details_bootstrap.html", {"course": course})


@login_required
def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    Enrollment.objects.get_or_create(user=request.user, course=course)
    return redirect("onlinecourse:course_details", course_id=course.id)


@login_required
def submit(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    enrollment = get_object_or_404(Enrollment, user=request.user, course=course)
    submission = Submission.objects.create(enrollment=enrollment)

    selected_ids = extract_answers(request)
    valid_choices = Choice.objects.filter(
        id__in=selected_ids,
        question__course=course,
    )
    submission.choices.set(valid_choices)

    return redirect(
        reverse(
            "onlinecourse:show_exam_result",
            kwargs={"course_id": course.id, "submission_id": submission.id},
        )
    )


def extract_answers(request):
    submitted_answers = []
    for key in request.POST:
        if key.startswith("choice"):
            try:
                submitted_answers.append(int(request.POST[key]))
            except (TypeError, ValueError):
                continue
    return submitted_answers


@login_required
def show_exam_result(request, course_id, submission_id):
    course = get_object_or_404(Course, pk=course_id)
    submission = get_object_or_404(
        Submission,
        pk=submission_id,
        enrollment__course=course,
        enrollment__user=request.user,
    )
    selected_ids = list(submission.choices.values_list("id", flat=True))
    questions = course.question_set.prefetch_related("choice_set").all()

    grade = 0
    question_results = []
    for question in questions:
        choices = list(question.choice_set.all())
        selected_choices = [choice for choice in choices if choice.id in selected_ids]
        is_correct = question.is_get_score(selected_ids)
        if is_correct:
            grade += question.grade
        question_results.append({
            "question": question,
            "choices": choices,
            "selected_choices": selected_choices,
            "correct_choices": [choice for choice in choices if choice.is_correct],
            "is_correct": is_correct,
        })

    context = {
        "course": course,
        "submission": submission,
        "selected_ids": selected_ids,
        "grade": grade,
        "question_results": question_results,
    }
    return render(request, "onlinecourse/exam_result.html", context)
