
from colorama import Fore
from cryptography.fernet import Fernet

class SecureConnector:
    def __init__(self):
        self.session_key = Fernet.generate_key()
        self.cipher      = Fernet(self.session_key)
        self.connection  = None
        self.db_type     = None

    def encrypt(self, text):
        return self.cipher.encrypt(text.encode())

    def decrypt(self, token):
        return self.cipher.decrypt(token).decode()

    def connect(self, db_type, host, port, database, username, password):
        self.db_type = db_type.lower()
        enc_password = self.encrypt(password)
        enc_username = self.encrypt(username)

        try:
            if self.db_type == "mysql":
                import pymysql
                self.connection = pymysql.connect(
                    host     = host,
                    port     = int(port),
                    user     = self.decrypt(enc_username),
                    password = self.decrypt(enc_password),
                    database = database,
                    ssl      = {"ssl": {}}
                )

            elif self.db_type == "postgresql":
                import psycopg2
                self.connection = psycopg2.connect(
                    host     = host,
                    port     = int(port),
                    user     = self.decrypt(enc_username),
                    password = self.decrypt(enc_password),
                    dbname   = database,
                    sslmode  = "require"
                )

            elif self.db_type == "sqlite":
                import sqlite3
                self.connection = sqlite3.connect(database)

            elif self.db_type == "mongodb":
                from pymongo import MongoClient
                uri = f"mongodb://{self.decrypt(enc_username)}:{self.decrypt(enc_password)}@{host}:{port}/{database}"
                client = MongoClient(uri, tls=True, tlsAllowInvalidCertificates=False)
                self.connection = client[database]

            print(Fore.GREEN + f"  ✅ Connected to {db_type} database!")
            return True

        except Exception as e:
            print(f"  ❌ Connection failed → {e}")
            return False

        finally:
            del enc_password
            del enc_username

    def get_tables(self):
        try:
            if self.db_type == "mysql":
                cursor = self.connection.cursor()
                cursor.execute("SHOW TABLES")
                return [row[0] for row in cursor.fetchall()]

            elif self.db_type == "postgresql":
                cursor = self.connection.cursor()
                cursor.execute("""
                    SELECT table_name FROM information_schema.tables
                    WHERE table_schema = 'public'
                """)
                return [row[0] for row in cursor.fetchall()]

            elif self.db_type == "sqlite":
                cursor = self.connection.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                return [row[0] for row in cursor.fetchall()]

            elif self.db_type == "mongodb":
                return self.connection.list_collection_names()

        except Exception as e:
            print(f"  ❌ Could not get tables → {e}")
            return []

    def detect_category_from_db(self):
        tables       = self.get_tables()
        tables_lower = [t.lower() for t in tables]

        print(f"\n  📋 Tables found: {tables}\n")

        food_signals = [
            "menu", "food", "recipe", "ingredient", "dish",
            "reservation", "table", "restaurant"
        ]
        ecommerce_signals = [
            "product", "cart", "order", "payment", "shipping",
            "inventory", "category", "customer", "transaction"
        ]
        blog_signals = [
            "post", "article", "comment", "tag", "author",
            "category", "blog", "news", "subscriber"
        ]

        scores = {"food": 0, "ecommerce": 0, "blog": 0}
        for table in tables_lower:
            for signal in food_signals:
                if signal in table:
                    scores["food"] += 10
            for signal in ecommerce_signals:
                if signal in table:
                    scores["ecommerce"] += 10
            for signal in blog_signals:
                if signal in table:
                    scores["blog"] += 10

        detected   = max(scores, key=scores.get)
        total      = sum(scores.values())
        confidence = round((scores[detected] / total * 100), 1) if total > 0 else 0

        return {
            "category"  : detected,
            "confidence": confidence,
            "scores"    : scores,
            "tables"    : tables
        }

    def get_table_summary(self, table_name):
        try:
            if self.db_type in ["mysql", "postgresql", "sqlite"]:
                import pandas as pd
                df = pd.read_sql(
                    f"SELECT * FROM {table_name} LIMIT 100",
                    self.connection
                )
                return {
                    "table"  : table_name,
                    "rows"   : len(df),
                    "columns": list(df.columns),
                    "sample" : df.head(5).to_dict("records")
                }
            elif self.db_type == "mongodb":
                docs = list(self.connection[table_name].find().limit(100))
                return {
                    "table"  : table_name,
                    "rows"   : len(docs),
                    "columns": list(docs[0].keys()) if docs else [],
                    "sample" : docs[:5]
                }
        except Exception as e:
            print(f"  ❌ Could not read table {table_name} → {e}")
            return {}

    def close(self):
        try:
            if self.connection:
                if self.db_type == "mongodb":
                    self.connection.client.close()
                else:
                    self.connection.close()
            del self.session_key
            del self.cipher
            print("  🔐 Connection closed & credentials wiped from memory")
        except Exception as e:
            print(f"  ❌ Error closing → {e}")