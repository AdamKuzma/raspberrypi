# Central app manager for easy app switching
# Add/remove/reorder apps in the APP_LIST below

import supervisor

# Define your app rotation order here - just add or reorder apps!
APP_LIST = [
    "clock.py",
    "weather.py",
    "colors.py",
]

def get_next_app(current_file, direction=1):
    """
    Get the next or previous app in the rotation based on current app.
    
    Args:
        current_file: The __file__ of the current app
        direction: 1 for next, -1 for previous
    
    Returns the app filename.
    """
    try:
        # Find current app in list
        for i, app in enumerate(APP_LIST):
            if current_file.endswith(app):
                # Return next/previous app (wraps around)
                next_index = (i + direction) % len(APP_LIST)
                return APP_LIST[next_index]
        
        # If current app not found, return first app
        return APP_LIST[0]
    except:
        # Fallback to first app
        return APP_LIST[0]

def switch_to_next_app(current_file):
    """
    Switch to the next app in the rotation.
    Call this for Channel Up or forward navigation.
    """
    next_app = get_next_app(current_file, direction=1)
    supervisor.set_next_code_file(next_app)
    supervisor.reload()

def switch_to_prev_app(current_file):
    """
    Switch to the previous app in the rotation.
    Call this for Channel Down or backward navigation.
    """
    prev_app = get_next_app(current_file, direction=-1)
    supervisor.set_next_code_file(prev_app)
    supervisor.reload()

