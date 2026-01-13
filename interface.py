from db import register_user, login_user
from answering_unit import AnsweringUnit

class Interface:
    def __init__(self):
        self.answering_unit = AnsweringUnit(["aiml_rules_1.json", "aiml_rules_2.json"])

    def run(self):
        print("=== Türkçe Diyalog Simülasyonu  ===")
        user = self.auth_menu()
        if not user:
            print("Çıkılıyor...")
            return

        print(f"\nHoşgeldin, {user}!")
        print("Çıkış için: 'çıkış' yaz. Öğretmek için: 'öğret: ...' yaz.\n")

        last_question = None

        while True:
            msg = input("Sen: ").strip()
            if not msg:
                continue

            if msg.lower() == "çıkış":
                print("Bot: Görüşürüz! 👋")
                break

            # Eğer önceki soru cevapsız kaldıysa ve kullanıcı öğretmek istiyorsa
            if last_question is not None:
                taught = self.answering_unit.teach_if_needed(last_question, msg)
                if taught:
                    print("Bot: Teşekkürler! Bunu öğrendim ✅")
                    last_question = None
                    continue

            # Normal cevap üret
            bot = self.answering_unit.get_answer(msg)
            print("Bot:", bot)

            # Eğer cevap bulunamadıysa last_question set et
            if "cevap bulamadım" in bot.lower():
                last_question = msg
            else:
                last_question = None

    def auth_menu(self):
        while True:
            print("\n1) Kayıt Ol\n2) Giriş Yap\n3) Çıkış")
            choice = input("Seçim: ").strip()

            if choice == "1":
                u = input("Kullanıcı adı: ").strip()
                p = input("Şifre: ").strip()
                ok = register_user(u, p)
                print("Kayıt başarılı ✅" if ok else "Bu kullanıcı adı zaten var ❌")
            elif choice == "2":
                u = input("Kullanıcı adı: ").strip()
                p = input("Şifre: ").strip()
                ok = login_user(u, p)
                if ok:
                    return u
                print("Giriş başarısız ❌")
            elif choice == "3":
                return None
            else:
                print("Geçersiz seçim.")
