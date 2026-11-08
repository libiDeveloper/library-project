def build_report(assignments, total_users):
    """
    דו\"ח סטטיסטי
    """
    regular_assignments = {
        user_id: room_id
        for user_id, room_id in assignments.items()
        if isinstance(room_id, int)
    }
    assigned_users = len(regular_assignments)
    unassigned_users = total_users - assigned_users
    return {
        "total_users": total_users,
        "assigned_users": assigned_users,
        "unassigned_users": unassigned_users
    }
