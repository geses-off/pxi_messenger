#Обновить модель базы данных
sudo docker volume rm $(sudo docker volume ls -q | grep postgres_data)

# Запуск
docker-compose up

# Остановка приложения
docker-compose down

# Полная очистка (включая БД)
docker compose down -v
