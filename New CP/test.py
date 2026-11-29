from backend.tools.timetable_tools import *

print("=== Free Faculty (Monday 10:00-11:00) ===")
print(get_free_faculty("Monday", "10:00-11:00"))

print("\n=== Free Rooms (Monday 10:00-11:00) ===")
print(get_free_rooms("Monday", "10:00-11:00"))

print("\n=== Workload: Anand Magar ===")
print(get_workload("Anand"))

print("\n=== Faculty Location: SRS on Monday at 10 ===")
print(get_faculty_location("SRS", "Monday", "10:00-11:00"))

print("\n=== Is AMM free on Tuesday at 13:00? ===")
print(is_faculty_free("AMM", "Tuesday", "13:00-14:00"))

print("\n=== RVK Timetable ===")
print(get_faculty_timetable("RVK"))

print("\n=== Free slots for SAP on Thursday ===")
print(find_free_slot("SAP", "Thursday"))

print("\n=== Who teaches AI? ===")
print(get_subject_faculty("AI"))

print("\n=== TY-A Monday lectures ===")
print(get_lecture("Monday", division="TY-A"))

print("\n=== Clash check for AMM ===")
print(check_faculty_clash("AMM"))
