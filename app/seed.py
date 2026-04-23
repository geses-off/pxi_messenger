import asyncio
import random
from faker import Faker
from passlib.context import CryptContext
from database import SESSIONLOCAL
import models

fake = Faker('ru_RU')
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def seed():
    common_password_hash = pwd_context.hash("123")
    
    async with SESSIONLOCAL() as db:
        usernames = [fake.unique.user_name() for _ in range(10)]
        
        new_users = [
            models.Users(
                username=name, 
                password=common_password_hash
            ) for name in usernames
        ]
        db.add_all(new_users)
        await db.flush()
        
        for _ in range(50):
            sender, receiver = random.sample(usernames, 2)
            msg = models.Messages(
                sender_name=sender,
                receiver_name=receiver,
                content=fake.sentence(nb_words=5)
            )
            db.add(msg)
        
        await db.commit()
        print(f" Создано {len(usernames)} пользователей.")
        print(f" Пароль для всех: 123")

if __name__ == "__main__":
    asyncio.run(seed())