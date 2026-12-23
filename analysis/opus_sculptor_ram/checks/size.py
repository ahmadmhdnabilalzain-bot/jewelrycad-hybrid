import sys; sys.path.insert(0,'.')
import numpy as np, form
v=form.build(.15).mesh()[0]
print('recorded H 42 x W 36 x D 20; clay turned about the ear axis:')
for a in range(-90,91,5):
    t=np.radians(a); y=v[:,1]*np.cos(t)-v[:,2]*np.sin(t); z=v[:,1]*np.sin(t)+v[:,2]*np.cos(t)
    print(a,'H',np.ptp(y).round(1),'D',np.ptp(z).round(1),end=' | ')
print()
nose=v[np.argmin(v@[0,.86,-.51])]; print('nose',nose)
