from pymongo import MongoClient, ASCENDING

client = MongoClient("mongodb://localhost:27017/")
db = client["HospitalDB"]
medicines = db["medicines"]
medicines.create_index([("medicine_id", ASCENDING)], unique=True)

sample_medicines = [
    {"medicine_id": 301, "name": "Paracetamol", "category": "Analgesic", "price": 25, "stock": 100, "manufacturer": "ABC Pharma"},
    {"medicine_id": 302, "name": "Amoxicillin", "category": "Antibiotic", "price": 85, "stock": 25, "manufacturer": "MediCare Labs"},
    {"medicine_id": 303, "name": "Cetirizine", "category": "Antihistamine", "price": 18, "stock": 60, "manufacturer": "HealthPlus"},
    {"medicine_id": 304, "name": "Omeprazole", "category": "Antacid", "price": 65, "stock": 18, "manufacturer": "ABC Pharma"},
    {"medicine_id": 305, "name": "Ibuprofen", "category": "Analgesic", "price": 45, "stock": 75, "manufacturer": "Wellness Pharma"},
    {"medicine_id": 306, "name": "Azithromycin", "category": "Antibiotic", "price": 120, "stock": 12, "manufacturer": "MediCare Labs"},
    {"medicine_id": 307, "name": "Vitamin C", "category": "Supplement", "price": 55, "stock": 40, "manufacturer": "NutriLife"},
    {"medicine_id": 308, "name": "ORS", "category": "Rehydration", "price": 22, "stock": 8, "manufacturer": "HealthPlus"}
]

if medicines.count_documents({}) == 0:
    medicines.insert_many(sample_medicines)
    print("Inserted 8 sample medicines into HospitalDB.medicines.")
else:
    print("Collection already contains data; seed records were not inserted again.")

# Add three embedded supplier examples to three medicine documents.
supplier_examples = [
    (301, {"name": "North Medical Supplies", "phone": "9876500011", "city": "Agra"}),
    (302, {"name": "Care Distributors", "phone": "9876500022", "city": "Delhi"}),
    (303, {"name": "City Pharma Wholesale", "phone": "9876500033", "city": "Mathura"})
]
for medicine_id, supplier in supplier_examples:
    medicines.update_one(
        {"medicine_id": medicine_id},
        {"$set": {"supplier": supplier}}
    )

print("Supplier information added to medicine IDs 301, 302 and 303.")
print("Total medicine documents:", medicines.count_documents({}))
client.close()
