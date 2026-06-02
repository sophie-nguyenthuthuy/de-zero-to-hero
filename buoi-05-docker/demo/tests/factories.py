"""factory-boy factories sinh dữ liệu mẫu VN cho test.

`_set_session(session)` được conftest gọi để gắn DB session hiện hành.
"""

from __future__ import annotations

import factory

from app.models import Course, Enrollment, Lesson, Student

# Danh sách tên VN & khoá học để dữ liệu trông thật.
_VN_NAMES = [
    "Nguyễn Văn An",
    "Trần Thị Bình",
    "Lê Hoàng Cường",
    "Phạm Thị Dung",
    "Vũ Minh Đức",
]
_COURSE_TITLES = [
    "Lập trình Python",
    "Tiếng Anh giao tiếp",
    "Luyện thi IELTS",
    "Data Engineer nền tảng",
]


class StudentFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Student
        sqlalchemy_session_persistence = "flush"

    full_name = factory.Iterator(_VN_NAMES)
    email = factory.Sequence(lambda n: f"hocvien{n}@hocmai.vn")


class CourseFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Course
        sqlalchemy_session_persistence = "flush"

    title = factory.Iterator(_COURSE_TITLES)
    price_vnd = 1_990_000
    capacity = 50


class LessonFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Lesson
        sqlalchemy_session_persistence = "flush"

    title = factory.Sequence(lambda n: f"Bài {n + 1}")
    order_index = factory.Sequence(lambda n: n)


class EnrollmentFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = Enrollment
        sqlalchemy_session_persistence = "flush"


def bind_session(session) -> None:
    """Gắn session cho tất cả factory (conftest gọi mỗi test)."""
    for fac in (StudentFactory, CourseFactory, LessonFactory, EnrollmentFactory):
        fac._meta.sqlalchemy_session = session
