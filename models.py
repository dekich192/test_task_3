from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Float, Text
from sqlalchemy.orm import relationship
from database import Base
from datetime import datetime


class Operator(Base):
    __tablename__ = "operators"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    max_active_clients = Column(Integer, default=10, nullable=False)
    current_active_clients = Column(Integer, default=0, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Связи
    client_assignments = relationship("ClientAssignment", back_populates="operator")
    contacts = relationship("Contact", back_populates="operator")
    competencies = relationship("OperatorCompetency", back_populates="operator")


class Client(Base):
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, nullable=True)
    first_contact_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_contact_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Связи
    contacts = relationship("Contact", back_populates="client")
    assignments = relationship("ClientAssignment", back_populates="client")


class Source(Base):
    __tablename__ = "sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Связи
    contacts = relationship("Contact", back_populates="source")
    competencies = relationship("OperatorCompetency", back_populates="source")


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)
    message = Column(Text, nullable=True)
    status = Column(String, default="pending", nullable=False)  # pending, assigned, completed, closed
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    assigned_at = Column(DateTime, nullable=True)

    # Связи
    client = relationship("Client", back_populates="contacts")
    source = relationship("Source", back_populates="contacts")
    operator = relationship("Operator", back_populates="contacts")


class OperatorCompetency(Base):
    __tablename__ = "operator_competencies"

    id = Column(Integer, primary_key=True, index=True)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    source_id = Column(Integer, ForeignKey("sources.id"), nullable=False)
    weight = Column(Float, default=1.0, nullable=False)

    # Связи
    operator = relationship("Operator", back_populates="competencies")
    source = relationship("Source", back_populates="competencies")


class ClientAssignment(Base):
    __tablename__ = "client_assignments"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    assigned_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    deactivated_at = Column(DateTime, nullable=True)

    # Связи
    client = relationship("Client", back_populates="assignments")
    operator = relationship("Operator", back_populates="client_assignments")
