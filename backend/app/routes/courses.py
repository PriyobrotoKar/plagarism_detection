from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_instructor
from ..models import Analysis, Assignment, Course
from ..schemas import AnalysisOut, AssignmentIn, AssignmentOut, CourseIn, CourseOut
from .deps import get_db

router = APIRouter(tags=["courses"], dependencies=[Depends(require_instructor)])


@router.post("/courses", response_model=CourseOut, status_code=201)
def create_course(body: CourseIn, db: Session = Depends(get_db)):
    course = Course(name=body.name)
    db.add(course)
    db.commit()
    return course


@router.get("/courses", response_model=list[CourseOut])
def list_courses(db: Session = Depends(get_db)):
    return list(db.scalars(select(Course).order_by(Course.created)))


@router.post("/courses/{course_id}/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(course_id: str, body: AssignmentIn, db: Session = Depends(get_db)):
    if db.get(Course, course_id) is None:
        raise HTTPException(404, "course not found")
    assignment = Assignment(course_id=course_id, name=body.name, language=body.language)
    db.add(assignment)
    db.commit()
    return assignment


@router.get("/courses/{course_id}/assignments", response_model=list[AssignmentOut])
def list_assignments(course_id: str, db: Session = Depends(get_db)):
    return list(db.scalars(select(Assignment).where(Assignment.course_id == course_id).order_by(Assignment.created)))


@router.get("/assignments/{assignment_id}/analyses", response_model=list[AnalysisOut])
def assignment_analyses(assignment_id: str, db: Session = Depends(get_db)):
    return list(db.scalars(select(Analysis).where(Analysis.assignment_id == assignment_id).order_by(Analysis.created.desc())))
