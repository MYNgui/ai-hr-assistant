"""Insert fictional demo profiles without overwriting existing records."""
from datetime import date

from sqlalchemy.dialects.postgresql import insert

from .database import engine
from .models import Employee

PROFILES = [
    ("Liam Chen", "Engineering", "Backend Developer"),
    ("Maya Tan", "Design", "Product Designer"),
    ("Jon Bell", "Marketing", "Content Strategist"),
    ("Noor Ali", "Finance", "Financial Analyst"),
    ("Theo Park", "Engineering", "QA Engineer"),
    ("Emma Lim", "People", "HR Specialist"),
    ("Daniel Cole", "Sales", "Account Executive"),
    ("Zara Lee", "Design", "UX Researcher"),
    ("Alex Wong", "Engineering", "Software Engineer"),
    ("Sofia Davis", "Marketing", "Marketing Lead"),
    ("Ethan Brooks", "Finance", "Accountant"),
    ("Aisha Morgan", "People", "HR Manager"),
]

if __name__ == "__main__":
    with engine.begin() as connection:
        for i, (name, department, position) in enumerate(PROFILES, start=1):
            connection.execute(insert(Employee).values(
                employee_id=f"EMP-{1000 + i}",
                full_name=name,
                email=name.lower().replace(" ", ".") + "@example.com",
                phone_number=f"+1 202 555 01{i:02}",
                department=department,
                job_position=position,
                date_joined=date(2023 + i // 5, i, i + 3),
                employment_status="inactive" if i in (2, 9) else "active",
            ).on_conflict_do_nothing())
