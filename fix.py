import os
import glob

files = [
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_top_donors.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_sponsor_animal.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_record_donation.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_material_donations.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_how_we_work.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_campaigns.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_animals.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_adoption.html',
    r'c:\Users\bobat\OneDrive\Desktop\CEP\templates\public_schedule_trip.html'
]

for f in files:
    if not os.path.exists(f): continue
    with open(f, 'r', encoding='utf-8') as file:
        content = file.read()
    
    if 'public_schedule_trip' in f:
        content = content.replace('; margin-top: 76px;', '')
        content = content.replace(' margin-top: 76px;', '')
    else:
        content = content.replace('style="margin-top: 76px;"', 'style="padding-top: 124px !important;"')
        
    with open(f, 'w', encoding='utf-8') as file:
        file.write(content)

print('Templates updated.')
