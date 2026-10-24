from auth import hash_password
from users import change_password

new_password = "NewSecurePassword123!"

change_password(
    "Patman",
    hash_password(new_password)
)