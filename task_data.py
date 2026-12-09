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
        (0.88, 0.48, 0.56, 1),

    "Urgent + Not Important":
        (0.92, 0.66, 0.37, 1),

    "Not Urgent + Important":
        (0.50, 0.66, 0.86, 1),

    "Not Urgent + Not Important":
        (0.61, 0.71, 0.68, 1),

}

CATEGORY_COLORS = {
    "Cleaning Chores": (0.25, 0.40, 0.49, 1),
    "Finances": (0.43, 0.30, 0.48, 1),
    "Shopping": (0.20, 0.43, 0.39, 1),
    "Self-Wellness": (0.50, 0.33, 0.35, 1),
    "Miscellaneous Chores": (0.39, 0.37, 0.26, 1),
}

DEFAULT_CATEGORY_COLOR = (0.36, 0.30, 0.45, 1)

CATEGORY_DISPLAY_NAMES = {
    "Miscellaneous Chores": "Miscellaneous",
}


# The five built-in categories, in display order. Captured before TASKS is
# replaced by the user's saved data, so it always lists the defaults.
BUILTIN_CATEGORIES = tuple(TASKS)


def display_category_name(category):
    return CATEGORY_DISPLAY_NAMES.get(category, category)


def category_color(category):
    return CATEGORY_COLORS.get(category, DEFAULT_CATEGORY_COLOR)
