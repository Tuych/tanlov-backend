# backend_api/apps/common/management/commands/load_regions.py
import json
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.common.models import Region, District


class Command(BaseCommand):
    help = "O'zbekiston viloyat va tumanlarini JSON ma'lumotlar asosida yuklash"

    def handle(self, *args, **options):
        # 1. VILOYATLAR MA'LUMOTI
        regions_data = [
            {"id": 2, "name_uz": "Andijon viloyati"},
            {"id": 3, "name_uz": "Buxoro viloyati"},
            {"id": 4, "name_uz": "Jizzax viloyati"},
            {"id": 5, "name_uz": "Qashqadaryo viloyati"},
            {"id": 6, "name_uz": "Navoiy viloyati"},
            {"id": 7, "name_uz": "Namangan viloyati"},
            {"id": 8, "name_uz": "Samarqand viloyati"},
            {"id": 10, "name_uz": "Sirdaryo viloyati"},
            {"id": 11, "name_uz": "Toshkent shahri"},
            {"id": 12, "name_uz": "Toshkent viloyati"},
            {"id": 13, "name_uz": "Farg'ona viloyati"},
            {"id": 14, "name_uz": "Xorazm viloyati"},
            {"id": 15, "name_uz": "Qoraqalpog'iston Respublikasi"},
            {"id": 5723, "name_uz": "Surxondaryo viloyati"},
        ]

        # 2. TUMANLAR MA'LUMOTI
        districts_data = [
            {"id": 16, "region_id": 2, "name_uz": "Oltinko'l tumani"},
            {"id": 17, "region_id": 2, "name_uz": "Andijon tumani"},
            {"id": 18, "region_id": 2, "name_uz": "Baliqchi tumani"},
            {"id": 19, "region_id": 2, "name_uz": "Bo'z tumani"},
            {"id": 20, "region_id": 2, "name_uz": "Buloqboshi tumani"},
            {"id": 21, "region_id": 2, "name_uz": "Jalaquduq tumani"},
            {"id": 22, "region_id": 2, "name_uz": "Izboskan tumani"},
            {"id": 23, "region_id": 2, "name_uz": "Ulug'nor tumani"},
            {"id": 24, "region_id": 2, "name_uz": "Qo'rg'ontepa tumani"},
            {"id": 25, "region_id": 2, "name_uz": "Asaka tumani"},
            {"id": 26, "region_id": 2, "name_uz": "Marxamat tumani"},
            {"id": 27, "region_id": 2, "name_uz": "Shahrixon tumani"},
            {"id": 28, "region_id": 2, "name_uz": "Paxtaobod tumani"},
            {"id": 29, "region_id": 2, "name_uz": "Xo'jaobod tumani"},
            {"id": 30, "region_id": 2, "name_uz": "Andijon"},
            {"id": 31, "region_id": 2, "name_uz": "Xonobod"},
            {"id": 32, "region_id": 3, "name_uz": "Olot tumani"},
            {"id": 33, "region_id": 3, "name_uz": "Buxoro tumani"},
            {"id": 34, "region_id": 3, "name_uz": "Vobkent tumani"},
            {"id": 35, "region_id": 3, "name_uz": "G'ijduvon tumani"},
            {"id": 36, "region_id": 3, "name_uz": "Kogon tumani"},
            {"id": 37, "region_id": 3, "name_uz": "Qorako'l tumani"},
            {"id": 38, "region_id": 3, "name_uz": "Qorovulbozor tumani"},
            {"id": 39, "region_id": 3, "name_uz": "Peshku tumani"},
            {"id": 40, "region_id": 3, "name_uz": "Romitan tumani"},
            {"id": 41, "region_id": 3, "name_uz": "Jondor tumani"},
            {"id": 42, "region_id": 3, "name_uz": "Shofirkon tumani"},
            {"id": 43, "region_id": 3, "name_uz": "Buxoro"},
            {"id": 44, "region_id": 3, "name_uz": "Kogon"},
            {"id": 45, "region_id": 4, "name_uz": "Arnasoy tumani"},
            {"id": 46, "region_id": 4, "name_uz": "Baxmal tumani"},
            {"id": 47, "region_id": 4, "name_uz": "G'allaorol tumani"},
            {"id": 49, "region_id": 4, "name_uz": "Do'stlik tumani"},
            {"id": 50, "region_id": 4, "name_uz": "Zomin tumani"},
            {"id": 51, "region_id": 4, "name_uz": "Zarbdor tumani"},
            {"id": 52, "region_id": 4, "name_uz": "Mirzacho'l tumani"},
            {"id": 53, "region_id": 4, "name_uz": "Zafarobod tumani"},
            {"id": 54, "region_id": 4, "name_uz": "Paxtakor tumani"},
            {"id": 55, "region_id": 4, "name_uz": "Forish tumani"},
            {"id": 56, "region_id": 4, "name_uz": "Yangiobod tumani"},
            {"id": 57, "region_id": 4, "name_uz": "Jizzax"},
            {"id": 58, "region_id": 5, "name_uz": "G'uzor tumani"},
            {"id": 59, "region_id": 5, "name_uz": "Dehqonobod tumani"},
            {"id": 60, "region_id": 5, "name_uz": "Qamashi tumani"},
            {"id": 61, "region_id": 5, "name_uz": "Qarshi tumani"},
            {"id": 62, "region_id": 5, "name_uz": "Koson tumani"},
            {"id": 63, "region_id": 5, "name_uz": "Kitob tumani"},
            {"id": 64, "region_id": 5, "name_uz": "Mirishkor tumani"},
            {"id": 65, "region_id": 5, "name_uz": "Muborak tumani"},
            {"id": 66, "region_id": 5, "name_uz": "Nishon tumani"},
            {"id": 67, "region_id": 5, "name_uz": "Kasbi tumani"},
            {"id": 68, "region_id": 5, "name_uz": "Chiroqchi tumani"},
            {"id": 69, "region_id": 5, "name_uz": "Shahrisabz tumani"},
            {"id": 70, "region_id": 5, "name_uz": "Yakkabog' tumani"},
            {"id": 71, "region_id": 5, "name_uz": "Qarshi"},
            {"id": 72, "region_id": 5, "name_uz": "Shahrisabz"},
            {"id": 73, "region_id": 6, "name_uz": "Konimex tumani"},
            {"id": 74, "region_id": 6, "name_uz": "Qiziltepa tumani"},
            {"id": 75, "region_id": 6, "name_uz": "Navbahor tumani"},
            {"id": 76, "region_id": 6, "name_uz": "Karmana tumani"},
            {"id": 77, "region_id": 6, "name_uz": "Nurota tumani"},
            {"id": 78, "region_id": 6, "name_uz": "Tomdi tumani"},
            {"id": 79, "region_id": 6, "name_uz": "Uchquduq tumani"},
            {"id": 80, "region_id": 6, "name_uz": "Xatirchi tumani"},
            {"id": 81, "region_id": 6, "name_uz": "Navoiy"},
            {"id": 83, "region_id": 7, "name_uz": "Mingbuloq tumani"},
            {"id": 84, "region_id": 7, "name_uz": "Kosonsoy tumani"},
            {"id": 85, "region_id": 7, "name_uz": "Namangan tumani"},
            {"id": 86, "region_id": 7, "name_uz": "Norin tumani"},
            {"id": 87, "region_id": 7, "name_uz": "Pop tumani"},
            {"id": 88, "region_id": 7, "name_uz": "To'raqo'rg'on tumani"},
            {"id": 89, "region_id": 7, "name_uz": "Uychi tumani"},
            {"id": 90, "region_id": 7, "name_uz": "Uchqo'rg'on tumani"},
            {"id": 91, "region_id": 7, "name_uz": "Chortoq tumani"},
            {"id": 92, "region_id": 7, "name_uz": "Chust tumani"},
            {"id": 93, "region_id": 7, "name_uz": "Yangiqo'rg'on tumani"},
            {"id": 94, "region_id": 7, "name_uz": "Namangan"},
            {"id": 95, "region_id": 8, "name_uz": "Oqdaryo tumani"},
            {"id": 96, "region_id": 8, "name_uz": "Bulung'ur tumani"},
            {"id": 97, "region_id": 8, "name_uz": "Jomboy tumani"},
            {"id": 98, "region_id": 8, "name_uz": "Ishtixon tumani"},
            {"id": 99, "region_id": 8, "name_uz": "Kattaqo'rg'on tumani"},
            {"id": 100, "region_id": 8, "name_uz": "Qo'shrabot tumani"},
            {"id": 101, "region_id": 8, "name_uz": "Narpay tumani"},
            {"id": 102, "region_id": 8, "name_uz": "Payariq tumani"},
            {"id": 103, "region_id": 8, "name_uz": "Pastdarg'om tumani"},
            {"id": 104, "region_id": 8, "name_uz": "Paxtachi tumani"},
            {"id": 105, "region_id": 8, "name_uz": "Samarqand tumani"},
            {"id": 106, "region_id": 8, "name_uz": "Nurobod tumani"},
            {"id": 107, "region_id": 8, "name_uz": "Urgut tumani"},
            {"id": 108, "region_id": 8, "name_uz": "Tayloq tumani"},
            {"id": 109, "region_id": 8, "name_uz": "Samarqand"},
            {"id": 110, "region_id": 8, "name_uz": "Kattaqo'rg'on"},
            {"id": 111, "region_id": 5723, "name_uz": "Oltinsoy tumani"},
            {"id": 112, "region_id": 5723, "name_uz": "Angor tumani"},
            {"id": 113, "region_id": 5723, "name_uz": "Boysun tumani"},
            {"id": 114, "region_id": 5723, "name_uz": "Muzrabot tumani"},
            {"id": 115, "region_id": 5723, "name_uz": "Denov tumani"},
            {"id": 116, "region_id": 5723, "name_uz": "Jarqo'rg'on tumani"},
            {"id": 117, "region_id": 5723, "name_uz": "Qumqo'rg'on tumani"},
            {"id": 118, "region_id": 5723, "name_uz": "Qiziriq tumani"},
            {"id": 119, "region_id": 5723, "name_uz": "Sariosiyo tumani"},
            {"id": 120, "region_id": 5723, "name_uz": "Termiz tumani"},
            {"id": 121, "region_id": 5723, "name_uz": "Uzun tumani"},
            {"id": 122, "region_id": 5723, "name_uz": "Sherobod tumani"},
            {"id": 123, "region_id": 5723, "name_uz": "Sho'rchi tumani"},
            {"id": 125, "region_id": 10, "name_uz": "Oqoltin tumani"},
            {"id": 126, "region_id": 10, "name_uz": "Boyovut tumani"},
            {"id": 127, "region_id": 10, "name_uz": "Sayxunobod tumani"},
            {"id": 128, "region_id": 10, "name_uz": "Guliston tumani"},
            {"id": 129, "region_id": 10, "name_uz": "Sardoba tumani"},
            {"id": 130, "region_id": 10, "name_uz": "Mirzaobod tumani"},
            {"id": 131, "region_id": 10, "name_uz": "Sirdaryo tumani"},
            {"id": 132, "region_id": 10, "name_uz": "Xovos tumani"},
            {"id": 133, "region_id": 10, "name_uz": "Guliston"},
            {"id": 134, "region_id": 10, "name_uz": "Shirin"},
            {"id": 135, "region_id": 10, "name_uz": "Yangiyer"},
            {"id": 137, "region_id": 11, "name_uz": "Uchtepa tumani"},
            {"id": 138, "region_id": 11, "name_uz": "Bektemir tumani"},
            {"id": 139, "region_id": 11, "name_uz": "Yunusobod tumani"},
            {"id": 140, "region_id": 11, "name_uz": "Mirzo Ulug'bek tumani"},
            {"id": 141, "region_id": 11, "name_uz": "Mirobod tumani"},
            {"id": 142, "region_id": 11, "name_uz": "Shayxontohur tumani"},
            {"id": 143, "region_id": 11, "name_uz": "Olmazor tumani"},
            {"id": 144, "region_id": 11, "name_uz": "Sirg'ali tumani"},
            {"id": 145, "region_id": 11, "name_uz": "Yakkasaroy tumani"},
            {"id": 146, "region_id": 11, "name_uz": "Yashnobod tumani"},
            {"id": 147, "region_id": 11, "name_uz": "Chilonzor tumani"},
            {"id": 148, "region_id": 12, "name_uz": "Oqqo'rg'on tumani"},
            {"id": 149, "region_id": 12, "name_uz": "Ohangaron tumani"},
            {"id": 150, "region_id": 12, "name_uz": "Bekobod tumani"},
            {"id": 151, "region_id": 12, "name_uz": "Bo'stonliq tumani"},
            {"id": 152, "region_id": 12, "name_uz": "Bo'ka tumani"},
            {"id": 154, "region_id": 12, "name_uz": "Zangiota tumani"},
            {"id": 155, "region_id": 12, "name_uz": "Yuqorichirchiq tumani"},
            {"id": 156, "region_id": 12, "name_uz": "Qibray tumani"},
            {"id": 157, "region_id": 12, "name_uz": "Parkent tumani"},
            {"id": 158, "region_id": 12, "name_uz": "Piskent tumani"},
            {"id": 159, "region_id": 12, "name_uz": "O'rtachirchiq tumani"},
            {"id": 160, "region_id": 12, "name_uz": "Chinoz tumani"},
            {"id": 161, "region_id": 12, "name_uz": "Yangiyo'l tumani"},
            {"id": 162, "region_id": 12, "name_uz": "Toshkent tumani"},
            {"id": 163, "region_id": 12, "name_uz": "Nurafshon"},
            {"id": 164, "region_id": 12, "name_uz": "Olmaliq"},
            {"id": 165, "region_id": 12, "name_uz": "Angren"},
            {"id": 166, "region_id": 12, "name_uz": "Bekobod"},
            {"id": 167, "region_id": 12, "name_uz": "Ohangaron"},
            {"id": 168, "region_id": 12, "name_uz": "Chirchiq"},
            {"id": 169, "region_id": 12, "name_uz": "Yangiyo'l"},
            {"id": 170, "region_id": 13, "name_uz": "Oltiariq tumani"},
            {"id": 171, "region_id": 13, "name_uz": "Qo'shtepa tumani"},
            {"id": 172, "region_id": 13, "name_uz": "Bog'dod tumani"},
            {"id": 173, "region_id": 13, "name_uz": "Buvayda tumani"},
            {"id": 174, "region_id": 13, "name_uz": "Beshariq tumani"},
            {"id": 175, "region_id": 13, "name_uz": "Quva tumani"},
            {"id": 176, "region_id": 13, "name_uz": "Uchko'prik tumani"},
            {"id": 177, "region_id": 13, "name_uz": "Rishton tumani"},
            {"id": 178, "region_id": 13, "name_uz": "So'x tumani"},
            {"id": 179, "region_id": 13, "name_uz": "Toshloq tumani"},
            {"id": 180, "region_id": 13, "name_uz": "O'zbekiston tumani"},
            {"id": 181, "region_id": 13, "name_uz": "Farg'ona tumani"},
            {"id": 182, "region_id": 13, "name_uz": "Dang'ara tumani"},
            {"id": 183, "region_id": 13, "name_uz": "Furqat tumani"},
            {"id": 184, "region_id": 13, "name_uz": "Yozyovon tumani"},
            {"id": 185, "region_id": 13, "name_uz": "Farg'ona"},
            {"id": 186, "region_id": 13, "name_uz": "Qo'qon"},
            {"id": 187, "region_id": 13, "name_uz": "Quvasoy"},
            {"id": 188, "region_id": 13, "name_uz": "Marg'ilon"},
            {"id": 189, "region_id": 14, "name_uz": "Bog'ot tumani"},
            {"id": 190, "region_id": 14, "name_uz": "Gurlan tumani"},
            {"id": 191, "region_id": 14, "name_uz": "Qo'shko'pir tumani"},
            {"id": 192, "region_id": 14, "name_uz": "Urganch tumani"},
            {"id": 193, "region_id": 14, "name_uz": "Xazorasp tumani"},
            {"id": 194, "region_id": 14, "name_uz": "Xonqa tumani"},
            {"id": 195, "region_id": 14, "name_uz": "Xiva tumani"},
            {"id": 196, "region_id": 14, "name_uz": "Shovot tumani"},
            {"id": 197, "region_id": 14, "name_uz": "Yangiariq tumani"},
            {"id": 198, "region_id": 14, "name_uz": "Yangibozor tumani"},
            {"id": 199, "region_id": 14, "name_uz": "Urganch"},
            {"id": 200, "region_id": 14, "name_uz": "Xiva"},
            {"id": 201, "region_id": 15, "name_uz": "Amudaryo tumani"},
            {"id": 202, "region_id": 15, "name_uz": "Beruniy tumani"},
            {"id": 203, "region_id": 15, "name_uz": "Qorao'zak tumani"},
            {"id": 204, "region_id": 15, "name_uz": "Kegeyli tumani"},
            {"id": 205, "region_id": 15, "name_uz": "Qo'ng'irot tumani"},
            {"id": 206, "region_id": 15, "name_uz": "Qanliko'l tumani"},
            {"id": 207, "region_id": 15, "name_uz": "Mo'ynoq tumani"},
            {"id": 208, "region_id": 15, "name_uz": "Nukus tumani"},
            {"id": 209, "region_id": 15, "name_uz": "Taxiatosh tumani"},
            {"id": 210, "region_id": 15, "name_uz": "Taxtako'pir tumani"},
            {"id": 211, "region_id": 15, "name_uz": "To'rtko'l tumani"},
            {"id": 212, "region_id": 15, "name_uz": "Xo'jayli tumani"},
            {"id": 213, "region_id": 15, "name_uz": "Chimboy tumani"},
            {"id": 214, "region_id": 15, "name_uz": "Shumanay tumani"},
            {"id": 215, "region_id": 15, "name_uz": "Ellikqal'a tumani"},
            {"id": 216, "region_id": 15, "name_uz": "Nukus"},
            {"id": 2905, "region_id": 4, "name_uz": "Sh.Rashidov tumani"},
            {"id": 2939, "region_id": 6, "name_uz": "Zarafshon"},
            {"id": 2981, "region_id": 5723, "name_uz": "Termiz"},
            {"id": 5867, "region_id": 12, "name_uz": "Quyichirchiq tumani"},
            {"id": 8574, "region_id": 10, "name_uz": "Baxt shaxar"},
            {"id": 8575, "region_id": 15, "name_uz": "Bo‘zatov tumani"},
            {"id": 8580, "region_id": 5723, "name_uz": "Bandixon tumani"},
            {"id": 8581, "region_id": 14, "name_uz": "Tuproqqal’a tumani"},
            {"id": 8584, "region_id": 6, "name_uz": "G‘ozg‘on tumani"},
            {"id": 8587, "region_id": 11, "name_uz": "Yangihayot tumani"},
            {"id": 8591, "region_id": 5, "name_uz": "Ko‘kdala tumani"},
            {"id": 8595, "region_id": 7, "name_uz": "Davlatobod tumani"},
            {"id": 8601, "region_id": 7, "name_uz": "Yangi Namangan tumani"},
        ]

        # 3. DB GA YUKLASH LOGIKASI
        self.stdout.write("Ma'lumotlar yuklanmoqda...")

        with transaction.atomic():
            # A) Viloyatlarni qo'shish
            count_regions = 0
            for item in regions_data:
                region, created = Region.objects.update_or_create(
                    id=item["id"],  # ID ni majburiy saqlaymiz
                    defaults={"name": item["name_uz"]},
                )
                if created:
                    count_regions += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"{count_regions} ta yangi viloyat qo'shildi (jami yangilandi)."
                )
            )

            # B) Tumanlarni qo'shish
            count_districts = 0
            for item in districts_data:
                # Region borligini tekshiramiz (odatda bo'lishi kerak, lekin ehtiyot shart)
                try:
                    region_instance = Region.objects.get(id=item["region_id"])

                    district, created = District.objects.update_or_create(
                        id=item["id"],
                        defaults={"region": region_instance, "name": item["name_uz"]},
                    )
                    if created:
                        count_districts += 1
                except Region.DoesNotExist:
                    self.stdout.write(
                        self.style.ERROR(
                            f"Xatolik: Tuman ID {item['id']} uchun Region ID {item['region_id']} topilmadi!"
                        )
                    )

            self.stdout.write(
                self.style.SUCCESS(f"{count_districts} ta yangi tuman qo'shildi.")
            )
            self.stdout.write(self.style.SUCCESS("JARAYON MUVAFFAQIYATLI YAKUNLANDI!"))
