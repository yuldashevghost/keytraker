import qrcode

url = "http://127.0.0.1:8000/key/215"

qr = qrcode.QRCode(
    version=1,  # size
    error_correction=qrcode.constants.ERROR_CORRECT_H,
    box_size=10,  # pixel size
    border=4,  # border
)

qr.add_data(url)
qr.make(fit=True)

img = qr.make_image(fill_color="black", back_color="white")
img.save("key_qr_custom.png")

print("Custom QR code yaratildi!")