from reportlab.pdfgen import canvas

def create_dummy_pdf(filename):
    c = canvas.Canvas(filename)
    c.drawString(100, 750, "Pakistan Freelancer Tax Guide 2024")
    c.drawString(100, 730, "Freelancers working with PSEB registration pay 0.25% to 1% tax.")
    c.drawString(100, 710, "Non-residents are subject to different rules.")
    c.drawString(100, 690, "Standard business tax slabs apply if not registered.")
    c.save()

if __name__ == "__main__":
    create_dummy_pdf("dummy_tax_guide.pdf")
    print("Created dummy_tax_guide.pdf")
