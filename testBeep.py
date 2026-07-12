import os
import time
import sys

from Rosmaster_Lib import Rosmaster
   
bot = Rosmaster(debug=True)
bot.create_receive_threading()
time.sleep(.1)
bot.set_beep(50)
time.sleep(.1)
