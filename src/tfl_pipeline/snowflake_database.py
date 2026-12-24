import os

import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

def get_snowflake_connection():
    
    snowflake_account = os.getenv("SNOWFLAKE_ACCOUNT")
    snowflake_user = os.getenv("SNOWFLAKE_USER")
    snowflake_role = os.getenv("SNOWFLAKE_ROLE")
    snowflake_warehouse = os.getenv("SNOWFLAKE_WAREHOUSE")
    snowflake_database = os.getenv("SNOWFLAKE_DATABASE")
    snowflake_schema = os.getenv("SNOWFLAKE_SCHEMA")
    snowflake_key_passphrase = os.getenv("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
    snowflake_key_path = os.getenv("SNOWFLAKE_PRIVATE_KEY_PATH")

    connection = snowflake.connector.connect(
        account=snowflake_account,
        user=snowflake_user,
        role =snowflake_role,
        warehouse=snowflake_warehouse,
        database=snowflake_database,
        schema=snowflake_schema,
        private_key_file=snowflake_key_path,
        private_key_file_pwd=snowflake_key_passphrase,
        authenticator="SNOWFLAKE_JWT"

    )

    return connection