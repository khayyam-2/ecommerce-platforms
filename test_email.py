import smtplib

sender = "abbasikhayyam37@gmail.com"
password = "oqyikzpghhyasgpa"  # NEW app password
recipient = "khayyamkhayyam024@gmail.com"

try:
    server = smtplib.SMTP_SSL("smtp.gmail.com", 465)  # SSL
    server.starttls()
    server.login(sender, password)
    server.sendmail(sender, recipient, "Test email body")
    print("Email sent successfully!")
except Exception as e:
    print(f"Error: {e}")
finally:
    server.quit()