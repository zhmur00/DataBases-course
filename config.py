import os


class Config:
    SECRET_KEY = 'secret-key-for-dev'
    DB_HOST = 'localhost'
    DB_PORT = '5432'
    DB_NAME = 'Raschetnoye'
    DB_USER = 'postgres'
    DB_PASSWORD = 'qoj164x'
    SQLALCHEMY_DATABASE_URI = "postgresql+psycopg2://postgres:qoj164x@localhost:5432/Raschetnoye"
    SQLALCHEMY_TRACK_MODIFICATIONS = False