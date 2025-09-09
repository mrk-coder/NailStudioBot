# models/review_models.py
from sqlalchemy import Column, Integer, String, Text, SmallInteger, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func

Base = declarative_base()

class ReviewCategory(Base):
    __tablename__ = "review_categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)  # например, "Обслуживание", "Услуги", "Интерьер"
    description = Column(Text)

    # Связь с отзывами
    reviews = relationship("Review", back_populates="category")

    def __repr__(self):
        return f"<ReviewCategory(id={self.id}, name='{self.name}')>"


class Review(Base):
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=False)  # ID пользователя Telegram
    category_id = Column(Integer, ForeignKey("review_categories.id"), nullable=False)
    rating = Column(SmallInteger, nullable=False)  # 1-5 звёзд
    comment = Column(Text)
    is_approved = Column(Boolean, default=False)  # Для модерации
    created_at = Column(DateTime, server_default=func.now())

    # Связи
    category = relationship("ReviewCategory", back_populates="reviews")

    def __repr__(self):
        return f"<Review(id={self.id}, user_id={self.user_id}, rating={self.rating})>"
