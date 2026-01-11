import time, board, digitalio, supervisor
import app_manager

# Which GPIO the KEY0 button uses (check your board pinout)
BTN_PIN = board.GP15

button = digitalio.DigitalInOut(BTN_PIN)
button.switch_to_input(pull=digitalio.Pull.UP)

# Start with first app in app_manager.APP_LIST
supervisor.set_next_code_file(app_manager.APP_LIST[0])
supervisor.reload()


print("DEPLOY TEST v1")
