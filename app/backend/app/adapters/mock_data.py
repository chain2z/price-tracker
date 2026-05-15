from app.adapters.base import ProductCandidateRaw


def make_mock_products(store_slug: str, store_name: str, base_url: str, price_offset: float = 0) -> list[ProductCandidateRaw]:
    # URLs are intentionally fake MVP placeholders so real scraping is never implied.
    rows = [
        ("skincare", "บิโอเร ยูวี อะควา ริช กันแดด 50g", "biore", "50g", 299, 359, 289, None, "ลด 20%", 35, "in_stock"),
        ("skincare", "บิโอเร กันแดด สูตรน้ำ 70g", "biore", "70g", 339, 399, None, 319, "ราคาสมาชิก", None, "in_stock"),
        ("skincare", "นีเวีย เมน โฟมล้างหน้า 100g", "nivea", "100g", 119, 149, 109, None, "โปรโมชัน", 35, "in_stock"),
        ("skincare", "นีเวีย โฟมล้างหน้า ไวท์เทนนิ่ง 150g", "nivea", "150g", 169, 199, None, 155, "สมาชิก", None, "out_of_stock"),
        ("skincare", "การ์นิเย่ เซรั่ม ครีม 50ml", "garnier", "50ml", 259, 299, 249, None, "ลดราคา", 29, "in_stock"),
        ("skincare", "วาสลีน เฮลธี้ ไบรท์ โลชั่น 400ml", "vaseline", "400ml", 169, 199, 159, None, "ลดพิเศษ", 35, "in_stock"),
        ("skincare", "วาสลีน ปิโตรเลียม เจลลี่ 50ml", "vaseline", "50ml", 89, 109, None, 79, "ราคาสมาชิก", 29, "in_stock"),
        ("skincare", "Vaseline Body Wash Gluta-Hya 425ml วาสลีน ครีมอาบน้ำ", "vaseline", "425ml", 179, 219, 169, None, "โปรโมชัน", 35, "in_stock"),
        ("skincare", "Vaseline Healthy Bright Body Cream 250ml วาสลีน บอดี้ครีม", "vaseline", "250ml", 159, 189, 149, None, "ลดพิเศษ", 35, "in_stock"),
        ("skincare", "Vaseline Gluta-Hya Serum Burst Lotion 330ml วาสลีน โลชั่น", "vaseline", "330ml", 229, 269, None, 209, "ราคาสมาชิก", None, "in_stock"),
        ("groceries", "คอลเกต ยาสีฟัน สูตรเกลือ 160g", "colgate", "160g", 89, 99, 79, None, "ซื้อคุ้มกว่า", 30, "in_stock"),
        ("groceries", "โดฟ แชมพู อินเทนซ์ รีแพร์ 450ml", "dove", "450ml", 189, 219, 179, None, "โปร", 35, "in_stock"),
        ("groceries", "นมเมจิ รสจืด 2 ลิตร", "meiji", "2 ลิตร", 94, None, None, None, None, 40, "in_stock"),
        ("groceries", "น้ำดื่ม 600ml แพ็ค 12 ขวด", None, "600ml แพ็ค", 55, 60, None, None, None, None, "in_stock"),
        ("groceries", "ข้าวหอมมะลิ 5kg", None, "5kg", 219, 249, 209, None, "ลดพิเศษ", 60, "in_stock"),
    ]
    products: list[ProductCandidateRaw] = []
    for index, row in enumerate(rows, start=1):
        category, title, brand, size_text, price, original, promo, member, discount, delivery, availability = row
        products.append(
            ProductCandidateRaw(
                store_slug=store_slug,
                store_name=store_name,
                title=title,
                brand=brand,
                size_text=size_text,
                product_url=f"{base_url}/mock/product-{index}",
                image_url=f"https://placehold.co/320x240?text={store_slug}+{index}",
                current_price=round(price + price_offset, 2),
                original_price=round(original + price_offset, 2) if original else None,
                promotion_price=round(promo + price_offset, 2) if promo else None,
                member_price=round(member + price_offset, 2) if member else None,
                discount_text=discount,
                delivery_fee=delivery,
                delivery_fee_status="available" if delivery is not None else "unknown",
                availability=availability,
                category=category,
                raw_payload={"mock": True, "source": store_slug, "category": category},
            )
        )
    return products
