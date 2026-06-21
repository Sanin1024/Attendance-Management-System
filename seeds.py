import random
import time as time_lib
from datetime import datetime, timedelta, date, time
from app import create_app
from app.extensions import db, bcrypt
from app.models.user import User
from app.models.student import Department, Student, StudentSubject
from app.models.subject import Subject, TeacherSubject, Timetable
from app.models.attendance import Attendance

def seed_database():
    import sys
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    start_time = time_lib.time()
    
    # 1. Departments (6 departments)
    print("Seeding departments...     ", end="", flush=True)
    dept_names = [
        "Computer Science and Engineering",
        "Electronics and Communication Engineering",
        "Mechanical Engineering",
        "Civil Engineering",
        "Electrical and Electronics Engineering",
        "Information Technology"
    ]
    depts_data = [{'name': name} for name in dept_names]
    db.session.bulk_insert_mappings(Department, depts_data)
    db.session.commit()
    
    depts = Department.query.order_by(Department.dept_id).all()
    dept_ids = [d.dept_id for d in depts]
    print("✓  6 departments")

    # Pre-hash password once to prevent CPU bottleneck (hashing 4,400 times would take 10+ minutes)
    hashed_password = bcrypt.generate_password_hash("password123").decode('utf-8')

    # 2. Admin (1 admin)
    print("Seeding admin...           ", end="", flush=True)
    admin_data = {
        'name': 'System Administrator',
        'email': 'admin@college.com',
        'password_hash': hashed_password,
        'role': 'admin',
        'dept_id': None
    }
    db.session.bulk_insert_mappings(User, [admin_data])
    db.session.commit()
    admin = User.query.filter_by(email='admin@college.com').first()
    print("✓  1 admin")

    # 3. Teachers (48 teachers, 8 per department)
    print("Seeding teachers...        ", end="", flush=True)
    teachers_data = []
    for i in range(1, 49):
        dept_idx = (i - 1) // 8
        teachers_data.append({
            'name': f"Professor Faculty {i}",
            'email': f"teacher{i}@college.com",
            'password_hash': hashed_password,
            'role': 'teacher',
            'dept_id': dept_ids[dept_idx]
        })
    db.session.bulk_insert_mappings(User, teachers_data)
    db.session.commit()
    teachers = User.query.filter_by(role='teacher').order_by(User.user_id).all()
    teacher_ids = [t.user_id for t in teachers]
    print("✓  48 teachers")

    # 4. Subjects — KTU 2019 Scheme (all 6 branches + common S1/S2)
    print("Seeding subjects...        ", end="", flush=True)

    # dept_map: short code -> dept_id
    dept_map = {d.name: d.dept_id for d in depts}
    cse_id  = dept_map["Computer Science and Engineering"]
    ece_id  = dept_map["Electronics and Communication Engineering"]
    me_id   = dept_map["Mechanical Engineering"]
    ce_id   = dept_map["Civil Engineering"]
    eee_id  = dept_map["Electrical and Electronics Engineering"]
    it_id   = dept_map["Information Technology"]

    # --------------- COMMON S1 ---------------
    common_s1 = [
        ("MAT 101",  "Linear Algebra and Calculus",                         None, 1),
        ("PHT 100",  "Engineering Physics A",                               None, 1),
        ("EST 100",  "Engineering Mechanics",                               None, 1),
        ("EST 120",  "Basics of Civil & Mechanical Engineering",            None, 1),
        ("HUN 101",  "Life Skills",                                         None, 1),
        ("PHL 120",  "Engineering Physics Lab",                             None, 1),
        ("ESL 120",  "Civil & Mechanical Workshop",                         None, 1),
    ]
    # --------------- COMMON S2 ---------------
    common_s2 = [
        ("MAT 102",  "Vector Calculus, Differential Equations and Transforms", None, 2),
        ("PHT 110",  "Engineering Physics B",                               None, 2),
        ("CYT 100",  "Engineering Chemistry",                               None, 2),
        ("EST 110",  "Engineering Graphics",                                None, 2),
        ("EST 130",  "Basics of Electrical & Electronics Engineering",      None, 2),
        ("HUN 102",  "Professional Communication",                          None, 2),
        ("EST 102",  "Programming in C",                                    None, 2),
        ("CYL 120",  "Engineering Chemistry Lab",                           None, 2),
        ("ESL 130",  "Electrical & Electronics Workshop",                   None, 2),
    ]

    # --------------- CSE S3-S8 ---------------
    cse_subjects = [
        # S3
        ("MAT 203",  "Discrete Mathematical Structures",                    cse_id, 3),
        ("CST 201",  "Data Structures",                                     cse_id, 3),
        ("CST 203",  "Logic System Design",                                 cse_id, 3),
        ("CST 205",  "Object Oriented Programming using Java",              cse_id, 3),
        ("HUT 200",  "Professional Ethics",                                 cse_id, 3),
        ("MCN 201",  "Sustainable Engineering",                             cse_id, 3),
        ("CSL 201",  "Data Structures Lab",                                 cse_id, 3),
        ("CSL 203",  "Object Oriented Programming Lab (in Java)",           cse_id, 3),
        # S4
        ("MAT 206",  "Graph Theory",                                        cse_id, 4),
        ("CST 202",  "Computer Organization and Architecture",              cse_id, 4),
        ("CST 204",  "Database Management Systems",                         cse_id, 4),
        ("CST 206",  "Operating Systems",                                   cse_id, 4),
        ("HUT 202",  "Industrial Economics & Foreign Trade",                cse_id, 4),
        ("MCN 202",  "Constitution of India",                               cse_id, 4),
        ("CSL 202",  "Digital Lab",                                         cse_id, 4),
        ("CSL 204",  "Database Management Systems Lab",                     cse_id, 4),
        # S5
        ("CST 301",  "Formal Languages and Automata Theory",                cse_id, 5),
        ("CST 303",  "Computer Networks",                                   cse_id, 5),
        ("CST 305",  "Laptop Architecture and Organization",                cse_id, 5),
        ("CST 307",  "Systems Programming",                                 cse_id, 5),
        ("MCN 301",  "Disaster Management",                                 cse_id, 5),
        ("CSE 501",  "Program Elective I",                                  cse_id, 5),
        ("CSL 331",  "System Software and Microprocessor Lab",              cse_id, 5),
        ("CSL 333",  "Database Lab",                                        cse_id, 5),
        # S6
        ("CST 302",  "Compiler Design",                                     cse_id, 6),
        ("CST 304",  "Computer Graphics and Image Processing",              cse_id, 6),
        ("CST 306",  "Algorithm Analysis and Design",                       cse_id, 6),
        ("HUT 300",  "Industrial Economics & Management",                   cse_id, 6),
        ("CSE 601",  "Program Elective II",                                 cse_id, 6),
        ("CSD 334",  "Miniproject",                                         cse_id, 6),
        ("CSL 332",  "Microprocessor and Embedded Systems Lab",             cse_id, 6),
        # S7
        ("CST 401",  "Artificial Intelligence",                             cse_id, 7),
        ("CSE 701",  "Program Elective III",                                cse_id, 7),
        ("CSE 702",  "Program Elective IV",                                 cse_id, 7),
        ("CSE 703",  "Program Elective V",                                  cse_id, 7),
        ("CSO 704",  "Open Elective",                                       cse_id, 7),
        ("MCN 401",  "Industrial Safety Engineering",                       cse_id, 7),
        ("CSQ 413",  "Seminar",                                             cse_id, 7),
        ("CSD 415",  "Project Phase I",                                     cse_id, 7),
        # S8
        ("CST 402",  "Distributed Computing",                               cse_id, 8),
        ("CSE 801",  "Program Elective VI",                                 cse_id, 8),
        ("CSO 802",  "Open Elective II",                                    cse_id, 8),
        ("CSD 416",  "Project Phase II",                                    cse_id, 8),
    ]

    # --------------- CE S3-S8 ---------------
    ce_subjects = [
        # S3
        ("MAT 201",  "Partial Differential Equations & Complex Analysis",   ce_id,  3),
        ("CET 201",  "Mechanics of Solids",                                 ce_id,  3),
        ("CET 203",  "Fluid Mechanics & Hydraulics",                        ce_id,  3),
        ("CET 205",  "Surveying & Geomatics",                               ce_id,  3),
        ("HUT 200C", "Professional Ethics",                                 ce_id,  3),
        ("MCN 201C", "Sustainable Engineering",                             ce_id,  3),
        ("CEL 201",  "Civil Engineering Planning & Drafting Lab",           ce_id,  3),
        ("CEL 203",  "Surveying Lab I",                                     ce_id,  3),
        # S4
        ("MAT 202",  "Advanced Numerical Methods",                          ce_id,  4),
        ("CET 202",  "Engineering Geology",                                 ce_id,  4),
        ("CET 204",  "Geotechnical Engineering I",                          ce_id,  4),
        ("CET 206",  "Transportation Engineering",                          ce_id,  4),
        ("HUT 202C", "Industrial Economics & Foreign Trade",                ce_id,  4),
        ("MCN 202C", "Constitution of India",                               ce_id,  4),
        ("CEL 202",  "Material Testing Lab I",                              ce_id,  4),
        ("CEL 204",  "Fluid Mechanics Lab",                                 ce_id,  4),
        # S5
        ("CET 301",  "Structural Analysis I",                               ce_id,  5),
        ("CET 303",  "Design of Concrete Structures I",                     ce_id,  5),
        ("CET 305",  "Geotechnical Engineering II",                         ce_id,  5),
        ("CET 307",  "Hydrology & Water Resources Engineering",             ce_id,  5),
        ("MCN 301C", "Disaster Management",                                 ce_id,  5),
        ("CEE 501",  "Program Elective I",                                  ce_id,  5),
        ("CEL 331",  "Material Testing Lab II",                             ce_id,  5),
        ("CEL 333",  "Geotechnical Engineering Lab",                        ce_id,  5),
        # S6
        ("CET 302",  "Structural Analysis II",                              ce_id,  6),
        ("CET 304",  "Advanced Structural Design",                          ce_id,  6),
        ("CET 306",  "Environmental Engineering",                           ce_id,  6),
        ("HUT 300C", "Industrial Economics & Management",                   ce_id,  6),
        ("CEE 601",  "Program Elective II",                                 ce_id,  6),
        ("CED 334",  "Miniproject",                                         ce_id,  6),
        ("CEL 332",  "Transportation Engineering Lab",                      ce_id,  6),
        # S7
        ("CET 401",  "Design of Steel Structures",                          ce_id,  7),
        ("CEE 701",  "Program Elective III",                                ce_id,  7),
        ("CEE 702",  "Program Elective IV",                                 ce_id,  7),
        ("CEE 703",  "Program Elective V",                                  ce_id,  7),
        ("CEO 704",  "Open Elective",                                       ce_id,  7),
        ("MCN 401C", "Industrial Safety Engineering",                       ce_id,  7),
        ("CEQ 413",  "Seminar",                                             ce_id,  7),
        ("CED 415",  "Project Phase I",                                     ce_id,  7),
        # S8
        ("CET 402",  "Quantity Surveying & Valuation",                      ce_id,  8),
        ("CEE 801",  "Program Elective VI",                                 ce_id,  8),
        ("CEO 802",  "Open Elective II",                                    ce_id,  8),
        ("CED 416",  "Project Phase II",                                    ce_id,  8),
    ]

    # --------------- ME S3-S8 ---------------
    me_subjects = [
        # S3
        ("MAT 201M", "Partial Differential Equations & Complex Analysis",   me_id,  3),
        ("MET 201",  "Mechanics of Solids",                                 me_id,  3),
        ("MET 203",  "Mechanics of Fluids",                                 me_id,  3),
        ("MET 205",  "Metallurgy & Material Science",                       me_id,  3),
        ("HUT 200M", "Professional Ethics",                                 me_id,  3),
        ("MCN 201M", "Sustainable Engineering",                             me_id,  3),
        ("MEL 201",  "Computer Aided Machine Drawing",                      me_id,  3),
        ("MEL 203",  "Materials Testing Lab",                               me_id,  3),
        # S4
        ("MAT 202M", "Advanced Numerical Methods",                          me_id,  4),
        ("MET 202",  "Engineering Thermodynamics",                          me_id,  4),
        ("MET 204",  "Manufacturing Process",                               me_id,  4),
        ("MET 206",  "Fluid Machinery",                                     me_id,  4),
        ("HUT 202M", "Industrial Economics & Foreign Trade",                me_id,  4),
        ("MCN 202M", "Constitution of India",                               me_id,  4),
        ("MEL 202",  "Fluid Mechanics & Machines Lab",                      me_id,  4),
        ("MEL 204",  "Machine Tools Lab I",                                 me_id,  4),
        # S5
        ("MET 301",  "Mechanics of Machinery",                              me_id,  5),
        ("MET 303",  "Thermal Engineering I",                               me_id,  5),
        ("MET 305",  "Industrial & Systems Engineering",                    me_id,  5),
        ("MET 307",  "Machine Design I",                                    me_id,  5),
        ("MCN 301M", "Disaster Management",                                 me_id,  5),
        ("MEE 501",  "Program Elective I",                                  me_id,  5),
        ("MEL 331",  "Machine Tools Lab II",                                me_id,  5),
        ("MEL 333",  "Thermal Engineering Lab I",                           me_id,  5),
        # S6
        ("MET 302",  "Heat and Mass Transfer",                              me_id,  6),
        ("MET 304",  "Dynamics of Machinery and Control Systems",           me_id,  6),
        ("MET 306",  "Advanced Manufacturing Technology",                   me_id,  6),
        ("HUT 300M", "Industrial Economics & Management",                   me_id,  6),
        ("MEE 601",  "Program Elective II",                                 me_id,  6),
        ("MED 334",  "Miniproject",                                         me_id,  6),
        ("MEL 332",  "CAD/CAM Lab",                                         me_id,  6),
        # S7
        ("MET 401",  "Design of Machine Elements II",                       me_id,  7),
        ("MEE 701",  "Program Elective III",                                me_id,  7),
        ("MEE 702",  "Program Elective IV",                                 me_id,  7),
        ("MEE 703",  "Program Elective V",                                  me_id,  7),
        ("MEO 704",  "Open Elective",                                       me_id,  7),
        ("MCN 401M", "Industrial Safety Engineering",                       me_id,  7),
        ("MEQ 413",  "Seminar",                                             me_id,  7),
        ("MED 415",  "Project Phase I",                                     me_id,  7),
        # S8
        ("MET 402",  "Mechatronics",                                        me_id,  8),
        ("MEE 801",  "Program Elective VI",                                 me_id,  8),
        ("MEO 802",  "Open Elective II",                                    me_id,  8),
        ("MED 416",  "Project Phase II",                                    me_id,  8),
    ]

    # --------------- EEE S3-S8 ---------------
    eee_subjects = [
        # S3
        ("MAT 201E", "Partial Differential Equations & Complex Analysis",   eee_id, 3),
        ("EET 201",  "Circuits and Networks",                               eee_id, 3),
        ("EET 203",  "Measurements and Instrumentation",                    eee_id, 3),
        ("EET 205",  "Analog Electronics",                                  eee_id, 3),
        ("HUT 200E", "Professional Ethics",                                 eee_id, 3),
        ("MCN 201E", "Sustainable Engineering",                             eee_id, 3),
        ("EEL 201",  "Circuits and Measurements Lab",                       eee_id, 3),
        ("EEL 203",  "Electronic Circuits Lab",                             eee_id, 3),
        # S4
        ("MAT 204",  "Probability, Random Processes and Numerical Methods", eee_id, 4),
        ("EET 202",  "DC Machines and Transformers",                        eee_id, 4),
        ("EET 204",  "Electromagnetic Theory",                              eee_id, 4),
        ("EET 206",  "Digital Electronics",                                 eee_id, 4),
        ("HUT 202E", "Industrial Economics & Foreign Trade",                eee_id, 4),
        ("MCN 202E", "Constitution of India",                               eee_id, 4),
        ("EEL 202",  "Electrical Machines Lab I",                           eee_id, 4),
        ("EEL 204",  "Digital Electronics Lab",                             eee_id, 4),
        # S5
        ("EET 301",  "Power Generation, Transmission and Protection",       eee_id, 5),
        ("EET 303",  "Linear Control Systems",                              eee_id, 5),
        ("EET 305",  "Advanced Control Systems",                            eee_id, 5),
        ("EET 307",  "Synchronous and Induction Machines",                  eee_id, 5),
        ("MCN 301E", "Disaster Management",                                 eee_id, 5),
        ("EEE 501",  "Program Elective I",                                  eee_id, 5),
        ("EEL 331",  "Digital Electronics and Embedded Systems Lab",        eee_id, 5),
        ("EEL 333",  "Electrical Machines Lab II",                          eee_id, 5),
        # S6
        ("EET 302",  "Power Electronics",                                   eee_id, 6),
        ("EET 304",  "Signals and Systems",                                 eee_id, 6),
        ("EET 306",  "Power System Analysis",                               eee_id, 6),
        ("HUT 300E", "Industrial Economics & Management",                   eee_id, 6),
        ("EEE 601",  "Program Elective II",                                 eee_id, 6),
        ("EED 334",  "Miniproject",                                         eee_id, 6),
        ("EEL 332",  "Power Systems Lab",                                   eee_id, 6),
        # S7
        ("EET 401",  "Advanced Power Electronics",                          eee_id, 7),
        ("EEE 701",  "Program Elective III",                                eee_id, 7),
        ("EEE 702",  "Program Elective IV",                                 eee_id, 7),
        ("EEE 703",  "Program Elective V",                                  eee_id, 7),
        ("EEO 704",  "Open Elective",                                       eee_id, 7),
        ("MCN 401E", "Industrial Safety Engineering",                       eee_id, 7),
        ("EEQ 413",  "Seminar",                                             eee_id, 7),
        ("EED 415",  "Project Phase I",                                     eee_id, 7),
        # S8
        ("EET 402",  "Electrical System Design & Estimation",               eee_id, 8),
        ("EEE 801",  "Program Elective VI",                                 eee_id, 8),
        ("EEO 802",  "Open Elective II",                                    eee_id, 8),
        ("EED 416",  "Project Phase II",                                    eee_id, 8),
    ]

    # --------------- ECE S3-S8 ---------------
    ece_subjects = [
        # S3
        ("MAT 201X", "Partial Differential Equations & Complex Analysis",   ece_id, 3),
        ("ECT 201",  "Solid State Devices",                                 ece_id, 3),
        ("ECT 203",  "Logic Circuit Design",                                ece_id, 3),
        ("ECT 205",  "Network Theory",                                      ece_id, 3),
        ("HUT 200X", "Professional Ethics",                                 ece_id, 3),
        ("MCN 201X", "Sustainable Engineering",                             ece_id, 3),
        ("ECL 201",  "Scientific Computing Lab",                            ece_id, 3),
        ("ECL 203",  "Logic Design Lab",                                    ece_id, 3),
        # S4
        ("MAT 204X", "Probability, Random Processes and Numerical Methods", ece_id, 4),
        ("ECT 202",  "Analog Circuits",                                     ece_id, 4),
        ("ECT 204",  "Signals and Systems",                                 ece_id, 4),
        ("ECT 206",  "Computer Architecture and Microcontrollers",          ece_id, 4),
        ("HUT 202X", "Industrial Economics & Foreign Trade",                ece_id, 4),
        ("MCN 202X", "Constitution of India",                               ece_id, 4),
        ("ECL 202",  "Analog Circuits and Simulation Lab",                  ece_id, 4),
        ("ECL 204",  "Microcontroller Lab",                                 ece_id, 4),
        # S5
        ("ECT 301",  "Linear Integrated Circuits",                          ece_id, 5),
        ("ECT 303",  "Digital Signal Processing",                           ece_id, 5),
        ("ECT 305",  "Analog and Digital Communication",                    ece_id, 5),
        ("ECT 307",  "Control Systems",                                     ece_id, 5),
        ("MCN 301X", "Disaster Management",                                 ece_id, 5),
        ("ECE 501",  "Program Elective I",                                  ece_id, 5),
        ("ECL 331",  "Analog Integrated Circuits and Simulation Lab",       ece_id, 5),
        ("ECL 333",  "Digital Signal Processing Lab",                       ece_id, 5),
        # S6
        ("ECT 302",  "Electromagnetics",                                    ece_id, 6),
        ("ECT 304",  "VLSI Design",                                         ece_id, 6),
        ("ECT 306",  "Information Theory and Coding",                       ece_id, 6),
        ("HUT 300X", "Industrial Economics & Management",                   ece_id, 6),
        ("ECE 601",  "Program Elective II",                                 ece_id, 6),
        ("ECD 334",  "Miniproject",                                         ece_id, 6),
        ("ECL 332",  "Communication Lab",                                   ece_id, 6),
        # S7
        ("ECT 401",  "Microwave and Antennas",                              ece_id, 7),
        ("ECE 701",  "Program Elective III",                                ece_id, 7),
        ("ECE 702",  "Program Elective IV",                                 ece_id, 7),
        ("ECE 703",  "Program Elective V",                                  ece_id, 7),
        ("ECO 704",  "Open Elective",                                       ece_id, 7),
        ("MCN 401X", "Industrial Safety Engineering",                       ece_id, 7),
        ("ECQ 413",  "Seminar",                                             ece_id, 7),
        ("ECD 415",  "Project Phase I",                                     ece_id, 7),
        # S8
        ("ECT 402",  "Instrumentation",                                     ece_id, 8),
        ("ECE 801",  "Program Elective VI",                                 ece_id, 8),
        ("ECO 802",  "Open Elective II",                                    ece_id, 8),
        ("ECD 416",  "Project Phase II",                                    ece_id, 8),
    ]

    # --------------- IT S3-S8 ---------------
    it_subjects = [
        # S3
        ("MAT 203T", "Discrete Mathematical Structures",                    it_id,  3),
        ("ITT 201",  "Digital System Design",                               it_id,  3),
        ("ITT 203",  "Data Communication",                                  it_id,  3),
        ("ITT 205",  "Problem Solving using Python",                        it_id,  3),
        ("HUT 200T", "Professional Ethics",                                 it_id,  3),
        ("MCN 201T", "Sustainable Engineering",                             it_id,  3),
        ("ITL 201",  "Digital Lab",                                         it_id,  3),
        ("ITL 203",  "Computer Programming Lab",                            it_id,  3),
        # S4
        ("MAT 208",  "Number Theory and Cryptography",                      it_id,  4),
        ("ITT 202",  "Computer Organization and Architecture",              it_id,  4),
        ("ITT 204",  "Computer Networks",                                   it_id,  4),
        ("ITT 206",  "Database Management Systems",                         it_id,  4),
        ("HUT 202T", "Industrial Economics & Foreign Trade",                it_id,  4),
        ("MCN 202T", "Constitution of India",                               it_id,  4),
        ("ITL 202",  "Computer Networks Lab",                               it_id,  4),
        ("ITL 204",  "Database Management Systems Lab",                     it_id,  4),
        # S5
        ("ITT 301",  "Web Technology",                                      it_id,  5),
        ("ITT 303",  "Theory of Computation",                               it_id,  5),
        ("ITT 305",  "Operating Systems",                                   it_id,  5),
        ("ITT 307",  "Formal Languages and Automata Theory",                it_id,  5),
        ("MCN 301T", "Disaster Management",                                 it_id,  5),
        ("ITE 501",  "Program Elective I",                                  it_id,  5),
        ("ITL 331",  "Microprocessor Lab",                                  it_id,  5),
        ("ITL 333",  "Web Technology Lab",                                  it_id,  5),
        # S6
        ("ITT 302",  "Software Engineering and Project Management",         it_id,  6),
        ("ITT 304",  "Algorithm Analysis and Design",                       it_id,  6),
        ("ITT 306",  "Data Science",                                        it_id,  6),
        ("HUT 300T", "Industrial Economics & Management",                   it_id,  6),
        ("ITE 601",  "Program Elective II",                                 it_id,  6),
        ("ITD 334",  "Miniproject",                                         it_id,  6),
        ("ITL 332",  "Computer Graphics and Image Processing Lab",          it_id,  6),
        # S7
        ("ITT 401",  "Object-Oriented Modeling and Design",                 it_id,  7),
        ("ITE 701",  "Program Elective III",                                it_id,  7),
        ("ITE 702",  "Program Elective IV",                                 it_id,  7),
        ("ITE 703",  "Program Elective V",                                  it_id,  7),
        ("ITO 704",  "Open Elective",                                       it_id,  7),
        ("MCN 401T", "Industrial Safety Engineering",                       it_id,  7),
        ("ITQ 413",  "Seminar",                                             it_id,  7),
        ("ITD 415",  "Project Phase I",                                     it_id,  7),
        # S8
        ("ITT 402",  "Cryptography and Network Security",                   it_id,  8),
        ("ITE 801",  "Program Elective VI",                                 it_id,  8),
        ("ITO 802",  "Open Elective II",                                    it_id,  8),
        ("ITD 416",  "Project Phase II",                                    it_id,  8),
    ]

    # Combine all subjects
    all_subjects_raw = (
        common_s1 + common_s2 +
        cse_subjects + ce_subjects + me_subjects +
        eee_subjects + ece_subjects + it_subjects
    )

    subjects_data = [
        {
            'subject_code': code,
            'subject_name': name,
            'dept_id':      dept_id,
            'semester':     sem,
            'total_weeks':  16
        }
        for code, name, dept_id, sem in all_subjects_raw
    ]

    db.session.bulk_insert_mappings(Subject, subjects_data)
    db.session.commit()
    subjects = Subject.query.order_by(Subject.subject_id).all()
    subject_ids = [s.subject_id for s in subjects]
    total_subjects = len(subjects_data)
    print(f"✓  {total_subjects} subjects")

    # Teacher-subject assignments: round-robin across all subjects using available teachers
    teacher_subjects_data = []
    for i, sub in enumerate(subjects):
        teacher_subjects_data.append({
            'teacher_id': teacher_ids[i % len(teacher_ids)],
            'subject_id': sub.subject_id
        })
    db.session.bulk_insert_mappings(TeacherSubject, teacher_subjects_data)
    db.session.commit()


    # 5. Timetable (3 slots per subject)
    print("Seeding timetable...       ", end="", flush=True)
    days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    timetable_data = []
    for i, sub_id in enumerate(subject_ids):
        slot_days = ['Mon', 'Wed', 'Fri'] if i % 2 == 0 else ['Tue', 'Thu', 'Sat']
        hour = 9 + (i % 4)
        start_t = time(hour, 0)
        end_t = time(hour + 1, 0)
        
        for d in slot_days:
            timetable_data.append({
                'subject_id': sub_id,
                'day_of_week': d,
                'start_time': start_t,
                'end_time': end_t
            })
    db.session.bulk_insert_mappings(Timetable, timetable_data)
    db.session.commit()
    
    timetable_slots = Timetable.query.order_by(Timetable.slot_id).all()
    subject_slots = {}
    for slot in timetable_slots:
        if slot.subject_id not in subject_slots:
            subject_slots[slot.subject_id] = []
        subject_slots[slot.subject_id].append(slot.slot_id)
    print(f"✓  {len(timetable_slots)} slots")

    # 6. Students (4320 students, 720 per department)
    print("Seeding students...")
    users_students_data = []
    for i in range(1, 4321):
        dept_idx = (i - 1) // 720
        users_students_data.append({
            'name': f"Student Name {i}",
            'email': f"student{i}@college.com",
            'password_hash': hashed_password,
            'role': 'student',
            'dept_id': dept_ids[dept_idx]
        })

    # Chunk user insert to print progress
    total_students = 4320
    chunk_size = 500
    for offset in range(0, total_students, chunk_size):
        chunk = users_students_data[offset:offset+chunk_size]
        db.session.bulk_insert_mappings(User, chunk)
        db.session.commit()
        progress = min(offset + chunk_size, total_students)
        print(f"  Progress: {progress} / {total_students}")

    student_user_records = User.query.filter_by(role='student').order_by(User.user_id).all()
    
    students_data = []
    for i, u in enumerate(student_user_records):
        dept_idx = i // 720
        students_data.append({
            'user_id': u.user_id,
            'roll_number': f"ROLL-{depts[dept_idx].name[:3].upper()}-{20260000 + i}",
            'semester': 3
        })
    db.session.bulk_insert_mappings(Student, students_data)
    db.session.commit()
    print("  Progress: 4320 / 4320  ✓")

    # 7. Registrations (8640 registrations)
    print("Registering subjects...    ", end="", flush=True)
    student_records = Student.query.order_by(Student.student_id).all()
    student_dept = {s.student_id: u.dept_id for s, u in zip(student_records, student_user_records)}
    
    dept_subjects = {d_id: [] for d_id in dept_ids}
    for sub in subjects:
        if sub.dept_id is not None:
            dept_subjects[sub.dept_id].append(sub.subject_id)
        
    dept_students = {d_id: [] for d_id in dept_ids}
    for s_id, d_id in student_dept.items():
        dept_students[d_id].append(s_id)

    student_subjects_data = []
    for d_id in dept_ids:
        s_ids = dept_students[d_id]
        sub_ids = dept_subjects[d_id]
        num_subs = len(sub_ids)
        
        for idx, s_id in enumerate(s_ids):
            sub1_id = sub_ids[idx % num_subs]
            sub2_id = sub_ids[(idx + 1) % num_subs]
            
            student_subjects_data.append({'student_id': s_id, 'subject_id': sub1_id})
            student_subjects_data.append({'student_id': s_id, 'subject_id': sub2_id})
            
    db.session.bulk_insert_mappings(StudentSubject, student_subjects_data)
    db.session.commit()
    print("✓  8,640 registrations")

    # 8. Attendance Seeding (259,200 records, exactly 30 per registration)
    print("Seeding attendance...")
    today = date.today()
    dates = [today - timedelta(days=d) for d in range(1, 31)]
    
    subject_teacher = {ts['subject_id']: ts['teacher_id'] for ts in teacher_subjects_data}
    registrations_list = StudentSubject.query.all()
    
    attendance_buffer = []
    record_count = 0
    total_records = 259200
    chunk_size_att = 10000
    
    for reg in registrations_list:
        s_id = reg.student_id
        sub_id = reg.subject_id
        teacher_id = subject_teacher.get(sub_id, admin.user_id)
        slot_ids = subject_slots.get(sub_id, [None])
        
        for d in dates:
            slot_id = slot_ids[record_count % len(slot_ids)] if slot_ids else None
            rand = random.random()
            if rand < 0.80:
                status = 'PRESENT'
            elif rand < 0.95:
                status = 'ABSENT'
            else:
                status = 'LEAVE'
                
            attendance_buffer.append({
                'student_id': s_id,
                'subject_id': sub_id,
                'slot_id': slot_id,
                'date': d,
                'status': status,
                'marked_by': teacher_id
            })
            record_count += 1
            
            if len(attendance_buffer) == chunk_size_att:
                db.session.bulk_insert_mappings(Attendance, attendance_buffer)
                db.session.commit()
                attendance_buffer = []
                print(f"  Progress: {record_count} / {total_records}")

    if attendance_buffer:
        db.session.bulk_insert_mappings(Attendance, attendance_buffer)
        db.session.commit()
        print(f"  Progress: {record_count} / {total_records}  ✓")

    elapsed = time_lib.time() - start_time
    
    print("\n═══════════════════════════")
    print("Seed Complete")
    print("Departments   :      6")
    print("Teachers      :     48")
    print("Students      :   4320")
    print(f"Subjects      :    {total_subjects}")
    print(f"Timetable     :    {len(timetable_slots)}")
    print("Registrations :   8640")
    print("Attendance    : 259,200")
    print(f"Time elapsed  :  ~{int(elapsed)}s")
    print("═══════════════════════════")

if __name__ == '__main__':
    app = create_app()
    with app.app_context():
        # Clear existing data first
        db.drop_all()
        db.create_all()
        seed_database()
