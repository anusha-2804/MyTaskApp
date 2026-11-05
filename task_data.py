
TASKS = {

    "Cleaning Chores": [
        {"name": "Clean bathroom", "priority": "Urgent + Important"},
        {"name": "Do laundry", "priority": "Urgent + Not Important"},
        {"name": "Organise wardrobe", "priority": "Not Urgent + Important"},
        {"name": "Clean windows", "priority": "Not Urgent + Not Important"},
        {"name": "Vacuum the floor", "priority": "Urgent + Important"},
    ],

    "Finances": [
        {"name": "Pay rent", "priority": "Urgent + Important"},
        {"name": "Check bank account", "priority": "Urgent + Not Important"},
        {"name": "Review monthly budget", "priority": "Not Urgent + Important"},
        {"name": "Organise old receipts", "priority": "Not Urgent + Not Important"},
    ],

    "Shopping": [
        {"name": "Buy groceries", "priority": "Urgent + Important"},
        {"name": "Buy household supplies", "priority": "Urgent + Not Important"},
        {"name": "Buy new clothes", "priority": "Not Urgent + Important"},
        {"name": "Browse online shops", "priority": "Not Urgent + Not Important"},
    ],

    "Self-Wellness": [
        {"name": "Exercise", "priority": "Not Urgent + Important"},
        {"name": "Skincare routine", "priority": "Urgent + Not Important"},
        {"name": "Read a book", "priority": "Not Urgent + Not Important"},
        {"name": "Book a health appointment", "priority": "Urgent + Important"},
    ],

    "Miscellaneous Chores": [
        {"name": "Reply to emails", "priority": "Urgent + Important"},
        {"name": "Organise documents", "priority": "Not Urgent + Important"},
        {"name": "Call a friend", "priority": "Not Urgent + Not Important"},
        {"name": "Sort out pending errands", "priority": "Urgent + Not Important"},
    ]

}


# Priority colour definitions

PRIORITY_COLORS = {

    "Urgent + Important":
        (0.95, 0.77, 0.77, 1),

    "Urgent + Not Important":
        (0.98, 0.87, 0.73, 1),

    "Not Urgent + Important":
        (0.78, 0.87, 0.97, 1),

    "Not Urgent + Not Important":
        (0.87, 0.90, 0.90, 1),

}
