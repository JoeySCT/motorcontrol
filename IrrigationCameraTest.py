from buildhat import Motor
import time

motor_c = Motor('C') #Irrigation
motor_d = Motor('D') #Camera


#motor_d.run_for_degrees(470,20) #Camera
time.sleep(3)
motor_d.run_for_degrees(470,-20) #Camera
#time.sleep(2)

#motor_c.run_for_degrees(360,-20) #Irrigation
#time.sleep(1)
motor_c.run_for_degrees(360,30) #Irrigation