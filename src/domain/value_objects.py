from enum import Enum


class UrgencyLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ProblemCategory(str, Enum):
    ORDER_STATUS = "order_status"
    REFUND = "refund"
    PRODUCT_DEFECT = "product_defect"
    DELIVERY = "delivery"
    ACCOUNT = "account"
    OTHER = "other"


class Sentiment(str, Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    FRUSTRATED = "frustrated"
    ANGRY = "angry"
