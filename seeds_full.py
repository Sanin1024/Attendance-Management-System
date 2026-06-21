import random
import time as time_lib
import sys
from datetime import datetime, timedelta, date, time
from app import create_app
from app.extensions import db, bcrypt
from app.models.user import User
from app.models.student import Department, Student, StudentSubject
from app.models.subject import Subject, TeacherSubject, Timetable
from app.models.attendance import Attendance

# Lists for Teachers and Students
FEMALE_TEACHER_NAMES = [
    "Ambika Nair", "Anuradha Menon", "Archana Pillai",
    "Deepa Varma", "Gayathri Krishnan", "Geetha Kumar",
    "Indira Das", "Jayasree Raj", "Kavitha Unnithan",
    "Lakshmi Namboothiri", "Meenakshi Thampi", "Nirmala Panicker",
    "Padmaja Warrier", "Priya Kurup", "Rajasree Panikkar",
    "Rekha Karunakaran", "Saritha Gopalakrishnan", "Seema Subramaniam",
    "Shobha Iyer", "Sindhu Mohan", "Sreeja Nair", "Sudha Menon",
    "Thankamani Pillai", "Uma Varma"
]

MALE_TEACHER_NAMES = [
    "Anilkumar Nair", "Biju Menon", "Chandran Pillai",
    "Deepak Varma", "George Krishnan", "Gopinath Kumar",
    "Harikumar Das", "Jacob Raj", "Jayakumar Unnithan",
    "Krishnakumar Namboothiri", "Manoj Thampi", "Mathew Panicker",
    "Mohan Warrier", "Murali Kurup", "Nandakumar Panikkar",
    "Pramod Karunakaran", "Rajesh Gopalakrishnan", "Rajan Subramaniam",
    "Rajeev Iyer", "Ramachandran Mohan", "Sajeev Nair", "Santhosh Menon",
    "Satheesh Pillai", "Vinod Varma"
]

GIRL_NAMES = [
    "Aishwarya", "Amala", "Ambika", "Anaswara", "Anjali",
    "Anupama", "Archana", "Arya", "Athira", "Ayisha", "Bhavana", "Bindhu",
    "Deepa", "Deepthi", "Divya", "Durga", "Fathima", "Gayathri", "Gouri",
    "Greeshma", "Haritha", "Indira", "Jyothi", "Kavitha", "Keerthana",
    "Lakshmi", "Lekha", "Madhuri", "Manjima", "Meera", "Minnu", "Nandana",
    "Neha", "Nithya", "Parvathy", "Pooja", "Priya", "Ragini", "Rakhee",
    "Remya", "Revathy", "Riya", "Sandhya", "Saranya", "Seethal", "Shilpa",
    "Shruti", "Sneha", "Soumya", "Sreelakshmi", "Sruthi", "Sudha", "Swathi",
    "Thanuja", "Theertha", "Thulasi", "Uma", "Varsha", "Vidya", "Vinitha"
]

BOY_NAMES = [
    "Abhijith", "Abhilash", "Adithyan", "Ajay", "Ajith",
    "Akash", "Amal", "Anand", "Anoop", "Anurag", "Arjun", "Arun", "Arunkumar",
    "Ashwin", "Aswin", "Bibin", "Deepak", "Devadas", "Dileep", "Fahad",
    "Gautham", "Gibin", "Gokul", "Gokulnath", "Harikrishna", "Harikumar",
    "Jithin", "Jobin", "Kiran", "Krishnadev", "Lijo", "Mathew", "Midhun",
    "Muhammed", "Navin", "Nikhil", "Nishant", "Nithin", "Pranav", "Rahul",
    "Rajesh", "Rakesh", "Ranjith", "Rohit", "Sachin", "Sajeev", "Sarath",
    "Shyam", "Sijin", "Sreejith", "Sreekanth", "Subin", "Sudheesh", "Suresh",
    "Thejus", "Unnikrishnan", "Varun", "Vineeth", "Vishal", "Vivek"
]

SURNAMES = [
    "Nair", "Menon", "Pillai", "Varma", "Krishnan", "Kumar",
    "Das", "Raj", "Unnithan", "Namboothiri", "Thampi", "Panicker", "Warrier",
    "Kurup", "Panikkar", "Karunakaran", "Gopalakrishnan", "Subramaniam",
    "Iyer", "Mohan"
]

SUBJECTS_LIST = {
    'CSE': [
        ('CSE101', 'Engineering Mathematics I', 1),
        ('CSE102', 'Programming Fundamentals in C', 1),
        ('CSE301', 'Data Structures and Algorithms', 3),
        ('CSE302', 'Database Management Systems', 3),
        ('CSE501', 'Operating Systems', 5),
        ('CSE502', 'Computer Networks', 5),
        ('CSE701', 'Machine Learning', 7),
        ('CSE702', 'Cloud Computing', 7)
    ],
    'CE': [
        ('CE101', 'Engineering Mathematics I', 1),
        ('CE102', 'Engineering Drawing', 1),
        ('CE301', 'Structural Analysis', 3),
        ('CE302', 'Fluid Mechanics', 3),
        ('CE501', 'Geotechnical Engineering', 5),
        ('CE502', 'Transportation Engineering', 5),
        ('CE701', 'Construction Management', 7),
        ('CE702', 'Environmental Engineering', 7)
    ],
    'ME': [
        ('ME101', 'Engineering Mathematics I', 1),
        ('ME102', 'Engineering Graphics', 1),
        ('ME301', 'Thermodynamics', 3),
        ('ME302', 'Manufacturing Processes', 3),
        ('ME501', 'Machine Design', 5),
        ('ME502', 'Heat and Mass Transfer', 5),
        ('ME701', 'Robotics and Automation', 7),
        ('ME702', 'Industrial Engineering', 7)
    ],
    'EEE': [
        ('EEE101', 'Engineering Mathematics I', 1),
        ('EEE102', 'Basic Electrical Engineering', 1),
        ('EEE301', 'Electrical Machines I', 3),
        ('EEE302', 'Circuit Theory', 3),
        ('EEE501', 'Power Systems', 5),
        ('EEE502', 'Control Systems', 5),
        ('EEE701', 'Power Electronics', 7),
        ('EEE702', 'Renewable Energy Systems', 7)
    ],
    'ECE': [
        ('ECE101', 'Engineering Mathematics I', 1),
        ('ECE102', 'Basic Electronics', 1),
        ('ECE301', 'Analog Circuits', 3),
        ('ECE302', 'Digital Electronics', 3),
        ('ECE501', 'Communication Systems', 5),
        ('ECE502', 'Microprocessors', 5),
        ('ECE701', 'VLSI Design', 7),
        ('ECE702', 'Embedded Systems', 7)
    ],
    'IT': [
        ('IT101', 'Engineering Mathematics I', 1),
        ('IT102', 'Problem Solving using Python', 1),
        ('IT301', 'Web Technologies', 3),
        ('IT302', 'Object Oriented Programming', 3),
        ('IT501', 'Software Engineering', 5),
        ('IT502', 'Cybersecurity Fundamentals', 5),
        ('IT701', 'Artificial Intelligence', 7),
        ('IT702', 'Blockchain Technology', 7)
    ]
}

def seed_database():
    # Reconfigure stdout to use UTF-8 (prevents checkmark UnicodeEncodeError on Windows console)
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

    # Safety check
    if User.query.count() > 5:
        print("Already seeded. Aborting.")
        return

    start_time = time_lib.time()

    try:
        # 1. Pre-hash passwords ONCE each
        hashed_student = bcrypt.generate_password_hash("Student@123").decode('utf-8')
        hashed_teacher = bcrypt.generate_password_hash("Teacher@123").decode('utf-8')
        hashed_admin = bcrypt.generate_password_hash("Admin@123").decode('utf-8')

        # 2. Departments
        print("Seeding departments...     ", end="", flush=True)
        departments_list = [
            "Computer Science and Engineering",
            "Civil Engineering",
            "Mechanical Engineering",
            "Electrical and Electronics Engineering",
            "Electronics and Communication Engineering",
            "Information Technology"
        ]
        dept_codes = ["CSE", "CE", "ME", "EEE", "ECE", "IT"]
        
        dept_mappings = [{'name': name} for name in departments_list]
        db.session.bulk_insert_mappings(Department, dept_mappings)
        db.session.commit()

        departments = Department.query.order_by(Department.dept_id).all()
        dept_ids = [d.dept_id for d in departments]
        print("✓  6 departments")

        # 3. Admin
        print("Seeding admin...           ", end="", flush=True)
        admin_data = {
            'name': "System Administrator",
            'email': "admin@college.com",
            'password_hash': hashed_admin,
            'role': "admin",
            'dept_id': None
        }
        db.session.bulk_insert_mappings(User, [admin_data])
        db.session.commit()
        admin = User.query.filter_by(email="admin@college.com").first()
        print("✓  1 admin")

        # 4. Teachers
        print("Seeding teachers...        ", end="", flush=True)
        teachers_data = []
        for dept_idx in range(6):
            dept_id = dept_ids[dept_idx]
            dept_code = dept_codes[dept_idx]
            
            for t_idx in range(8):
                # 4 female, 4 male. Alternate F, M, F, M, F, M, F, M
                if t_idx % 2 == 0:
                    name = FEMALE_TEACHER_NAMES[dept_idx * 4 + (t_idx // 2)]
                else:
                    name = MALE_TEACHER_NAMES[dept_idx * 4 + (t_idx // 2)]
                
                first_name = name.split()[0].lower()
                email = f"{first_name}.{dept_code.lower()}@college.com"
                
                teachers_data.append({
                    'name': name,
                    'email': email,
                    'password_hash': hashed_teacher,
                    'role': "teacher",
                    'dept_id': dept_id
                })
        db.session.bulk_insert_mappings(User, teachers_data)
        db.session.commit()

        teachers_list = User.query.filter_by(role='teacher').order_by(User.user_id).all()
        teachers_by_dept = {d_id: [] for d_id in dept_ids}
        for t in teachers_list:
            teachers_by_dept[t.dept_id].append(t.user_id)
        print("✓  48 teachers")

        # 5. Subjects
        print("Seeding subjects...        ", end="", flush=True)
        subjects_data = []
        for dept_idx in range(6):
            dept_code = dept_codes[dept_idx]
            dept_id = dept_ids[dept_idx]
            sub_list = SUBJECTS_LIST[dept_code]
            
            for sub_code, sub_name, sem in sub_list:
                subjects_data.append({
                    'subject_code': sub_code,
                    'subject_name': sub_name,
                    'dept_id': dept_id,
                    'semester': sem,
                    'total_weeks': 16
                })
        db.session.bulk_insert_mappings(Subject, subjects_data)
        db.session.commit()

        subjects_list = Subject.query.order_by(Subject.subject_id).all()
        subjects_by_dept = {d_id: [] for d_id in dept_ids}
        for sub in subjects_list:
            subjects_by_dept[sub.dept_id].append(sub)
        print("✓  48 subjects")

        # Sequentially map teachers to subjects
        teacher_subjects_data = []
        for d_id in dept_ids:
            dept_t_ids = teachers_by_dept[d_id]
            dept_subs = subjects_by_dept[d_id]
            for idx in range(8):
                teacher_subjects_data.append({
                    'teacher_id': dept_t_ids[idx],
                    'subject_id': dept_subs[idx].subject_id
                })
        db.session.bulk_insert_mappings(TeacherSubject, teacher_subjects_data)
        db.session.commit()

        # 6. Timetable
        print("Seeding timetable...       ", end="", flush=True)
        timetable_data = []
        for d_id in dept_ids:
            dept_subs = subjects_by_dept[d_id]
            for idx, sub in enumerate(dept_subs):
                pattern = idx % 4
                sub_id = sub.subject_id
                
                if pattern == 0:
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Mon', 'start_time': time(9, 0), 'end_time': time(10, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Wed', 'start_time': time(9, 0), 'end_time': time(10, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Fri', 'start_time': time(9, 0), 'end_time': time(10, 0)})
                elif pattern == 1:
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Mon', 'start_time': time(10, 0), 'end_time': time(11, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Tue', 'start_time': time(10, 0), 'end_time': time(11, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Thu', 'start_time': time(10, 0), 'end_time': time(11, 0)})
                elif pattern == 2:
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Tue', 'start_time': time(11, 0), 'end_time': time(12, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Wed', 'start_time': time(11, 0), 'end_time': time(12, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Fri', 'start_time': time(11, 0), 'end_time': time(12, 0)})
                elif pattern == 3:
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Mon', 'start_time': time(14, 0), 'end_time': time(15, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Wed', 'start_time': time(14, 0), 'end_time': time(15, 0)})
                    timetable_data.append({'subject_id': sub_id, 'day_of_week': 'Thu', 'start_time': time(14, 0), 'end_time': time(15, 0)})
        db.session.bulk_insert_mappings(Timetable, timetable_data)
        db.session.commit()

        timetable_records = Timetable.query.filter_by(is_active=True).order_by(Timetable.slot_id).all()
        subject_first_slot = {}
        for slot in timetable_records:
            if slot.subject_id not in subject_first_slot:
                subject_first_slot[slot.subject_id] = slot.slot_id
        print("✓  144 slots")

        # 7. Students
        print("Seeding students...")
        users_students_data = []
        student_details_by_email = {}

        for dept_idx in range(6):
            dept_code = dept_codes[dept_idx]
            dept_id = dept_ids[dept_idx]
            
            for year in range(1, 5):
                admission_year = 2025 - year
                semester = [1, 3, 5, 7][year - 1]
                
                for classroom in ['A', 'B', 'C']:
                    for num in range(1, 61):
                        if num <= 30:
                            first = GIRL_NAMES[(num - 1) % len(GIRL_NAMES)]
                        else:
                            first = BOY_NAMES[(num - 31) % len(BOY_NAMES)]
                        
                        surname = SURNAMES[(num - 1) % len(SURNAMES)]
                        full_name = f"{first} {surname}"
                        roll = f"{dept_code}{admission_year}{classroom}{num:03d}"
                        email = f"{roll.lower()}@college.com"
                        
                        users_students_data.append({
                            'name': full_name,
                            'email': email,
                            'password_hash': hashed_student,
                            'role': "student",
                            'dept_id': dept_id
                        })
                        
                        student_details_by_email[email] = {
                            'roll_number': roll,
                            'semester': semester
                        }

        # Bulk insert students users in chunks of 500
        total_students = 4320
        chunk_size_stud = 500
        for offset in range(0, total_students, chunk_size_stud):
            chunk = users_students_data[offset:offset+chunk_size_stud]
            db.session.bulk_insert_mappings(User, chunk)
            db.session.commit()
            progress = min(offset + chunk_size_stud, total_students)
            print(f"  Progress: {progress} / {total_students}")

        student_users = User.query.filter_by(role='student').order_by(User.user_id).all()
        student_profiles = []
        for su in student_users:
            details = student_details_by_email[su.email]
            student_profiles.append({
                'user_id': su.user_id,
                'roll_number': details['roll_number'],
                'semester': details['semester']
            })
        db.session.bulk_insert_mappings(Student, student_profiles)
        db.session.commit()
        print("  Progress: 4320 / 4320  ✓")

        # 8. Student-Subject Registration
        print("Registering subjects...    ", end="", flush=True)
        students = Student.query.order_by(Student.student_id).all()
        student_user_dept = {su.user_id: su.dept_id for su in student_users}

        # Group subjects by (dept_id, semester)
        subjects_by_dept_sem = {}
        for sub in subjects_list:
            key = (sub.dept_id, sub.semester)
            if key not in subjects_by_dept_sem:
                subjects_by_dept_sem[key] = []
            subjects_by_dept_sem[key].append(sub.subject_id)

        registrations_data = []
        for s in students:
            d_id = student_user_dept[s.user_id]
            key = (d_id, s.semester)
            sub_ids = subjects_by_dept_sem.get(key, [])
            for sub_id in sub_ids:
                registrations_data.append({
                    'student_id': s.student_id,
                    'subject_id': sub_id
                })

        chunk_size_reg = 2000
        for offset in range(0, len(registrations_data), chunk_size_reg):
            chunk = registrations_data[offset:offset+chunk_size_reg]
            db.session.bulk_insert_mappings(StudentSubject, chunk)
            db.session.commit()
        print("✓  8,640 registrations")

        # 9. Attendance Seeding (30 working days)
        print("Seeding attendance...")
        working_days = []
        current_date = date.today() - timedelta(days=1)
        while len(working_days) < 30:
            if current_date.weekday() != 6: # skip Sundays
                working_days.append(current_date)
            current_date -= timedelta(days=1)
        working_days.reverse()

        subject_teacher_map = {}
        teacher_subjects = TeacherSubject.query.filter_by(is_active=True).all()
        for ts in teacher_subjects:
            subject_teacher_map[ts.subject_id] = ts.teacher_id

        registrations = StudentSubject.query.filter_by(is_active=True).all()
        attendance_records = []
        total_att_records = len(registrations) * len(working_days)
        record_count = 0
        chunk_size_att = 10000

        for reg in registrations:
            teacher_id = subject_teacher_map.get(reg.subject_id, admin.user_id)
            slot_id = subject_first_slot.get(reg.subject_id)
            
            for day in working_days:
                status = random.choices(['PRESENT', 'ABSENT', 'LEAVE'], weights=[75, 20, 5], k=1)[0]
                attendance_records.append({
                    'student_id': reg.student_id,
                    'subject_id': reg.subject_id,
                    'slot_id': slot_id,
                    'date': day,
                    'status': status,
                    'marked_by': teacher_id
                })
                record_count += 1
                
                if len(attendance_records) == chunk_size_att:
                    db.session.bulk_insert_mappings(Attendance, attendance_records)
                    db.session.commit()
                    attendance_records = []
                    print(f"  Progress: {record_count} / {total_att_records}")

        if attendance_records:
            db.session.bulk_insert_mappings(Attendance, attendance_records)
            db.session.commit()
            print(f"  Progress: {record_count} / {total_att_records}  ✓")

        elapsed = time_lib.time() - start_time
        
        print("\n═══════════════════════════")
        print("Seed Complete")
        print("Departments   :      6")
        print("Teachers      :     48")
        print("Students      :   4320")
        print("Subjects      :     48")
        print("Timetable     :    144 slots")
        print("Registrations :   8,640")
        print(f"Attendance    : ~259,200 records")
        print(f"Time elapsed  :  {int(elapsed)}s")
        print("═══════════════════════════")

    except Exception as e:
        db.session.rollback()
        print(f"\nError seeding database: {str(e)}")
        raise e

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        # Clear existing data first
        db.drop_all()
        db.create_all()
        seed_database()
