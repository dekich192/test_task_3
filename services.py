import random
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from models import Operator, Source, Contact, Client, ClientAssignment, OperatorCompetency
from schemas import (
    OperatorCreate, OperatorUpdate, SourceCreate, ContactCreate, 
    ContactDistributionRequest, ClientCreate, SourceDistributionConfig,
    DistributionStats, ClientStats, SystemStats
)
from typing import Optional, List, Tuple, Dict
from datetime import datetime


class OperatorService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_operator(self, operator: OperatorCreate):
        db_operator = Operator(**operator.dict())
        self.db.add(db_operator)
        self.db.commit()
        self.db.refresh(db_operator)
        return db_operator
    
    def get_operators(self, skip: int = 0, limit: int = 100):
        return self.db.query(Operator).offset(skip).limit(limit).all()
    
    def get_operator(self, operator_id: int):
        return self.db.query(Operator).filter(Operator.id == operator_id).first()
    
    def update_operator(self, operator_id: int, operator_update: OperatorUpdate):
        operator = self.get_operator(operator_id)
        if not operator:
            return None
        
        update_data = operator_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(operator, field, value)
        
        self.db.commit()
        self.db.refresh(operator)
        return operator
    
    def delete_operator(self, operator_id: int):
        operator = self.get_operator(operator_id)
        if not operator:
            return False
        
        self.db.delete(operator)
        self.db.commit()
        return True


class SourceService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_source(self, source: SourceCreate):
        db_source = Source(**source.dict())
        self.db.add(db_source)
        self.db.commit()
        self.db.refresh(db_source)
        return db_source
    
    def get_sources(self, skip: int = 0, limit: int = 100):
        return self.db.query(Source).offset(skip).limit(limit).all()
    
    def get_source(self, source_id: int):
        return self.db.query(Source).filter(Source.id == source_id).first()


class ClientService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_or_create_client(self, external_id: str, name: Optional[str] = None):
        # Ищем существующего клиента
        client = self.db.query(Client).filter(Client.external_id == external_id).first()
        
        if client:
            # Обновляем время последнего контакта
            client.last_contact_at = datetime.utcnow()
            if name and not client.name:
                client.name = name
            self.db.commit()
            self.db.refresh(client)
            return client, False
        else:
            # Создаем нового клиента
            client = Client(
                external_id=external_id,
                name=name,
                first_contact_at=datetime.utcnow(),
                last_contact_at=datetime.utcnow()
            )
            self.db.add(client)
            self.db.commit()
            self.db.refresh(client)
            return client, True
    
    def get_clients(self, skip: int = 0, limit: int = 100):
        return self.db.query(Client).offset(skip).limit(limit).all()
    
    def get_client(self, client_id: int):
        return self.db.query(Client).filter(Client.id == client_id).first()


class ContactService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_contact(self, contact: ContactCreate, client_id: int):
        db_contact = Contact(
            client_id=client_id,
            source_id=contact.source_id,
            message=contact.message,
            status="pending"
        )
        self.db.add(db_contact)
        self.db.commit()
        self.db.refresh(db_contact)
        return db_contact
    
    def get_contacts(self, skip: int = 0, limit: int = 100):
        return self.db.query(Contact).offset(skip).limit(limit).all()
    
    def get_contact(self, contact_id: int):
        return self.db.query(Contact).filter(Contact.id == contact_id).first()
    
    def assign_contact_to_operator(self, contact_id: int, operator_id: int):
        contact = self.get_contact(contact_id)
        if not contact:
            return None
        
        # Проверяем существование оператора
        operator = self.db.query(Operator).filter(Operator.id == operator_id).first()
        if not operator:
            return None
        
        contact.operator_id = operator_id
        contact.status = "assigned"
        contact.assigned_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(contact)
        return contact


class ClientAssignmentService:
    def __init__(self, db: Session):
        self.db = db
    
    def assign_client_to_operator(self, client_id: int, operator_id: int):
        # Проверяем, есть ли уже активное назначение
        existing = (
            self.db.query(ClientAssignment)
            .filter(
                ClientAssignment.client_id == client_id,
                ClientAssignment.is_active == True
            )
            .first()
        )
        
        if existing:
            # Деактивируем старое назначение
            existing.is_active = False
            existing.deactivated_at = datetime.utcnow()
        
        # Создаем новое назначение
        assignment = ClientAssignment(
            client_id=client_id,
            operator_id=operator_id,
            is_active=True,
            assigned_at=datetime.utcnow()
        )
        
        self.db.add(assignment)
        
        # Обновляем счетчик активных клиентов оператора
        self._update_operator_active_clients(operator_id)
        
        self.db.commit()
        self.db.refresh(assignment)
        return assignment
    
    def get_active_assignment(self, client_id: int):
        return (
            self.db.query(ClientAssignment)
            .filter(
                ClientAssignment.client_id == client_id,
                ClientAssignment.is_active == True
            )
            .first()
        )
    
    def _update_operator_active_clients(self, operator_id: int):
        # Пересчитываем количество активных клиентов оператора
        active_count = (
            self.db.query(ClientAssignment)
            .filter(
                ClientAssignment.operator_id == operator_id,
                ClientAssignment.is_active == True
            )
            .count()
        )
        
        operator = self.db.query(Operator).filter(Operator.id == operator_id).first()
        if operator:
            operator.current_active_clients = active_count


class DistributionService:
    def __init__(self, db: Session):
        self.db = db
    
    def _select_operator_by_weights(self, operators_with_competencies: List[Tuple[Operator, OperatorCompetency]]) -> Optional[Operator]:
        """
        Выбирает оператора на основе весов с использованием вероятностного подхода.
        """
        if not operators_with_competencies:
            return None
        
        # Извлекаем операторов и их веса
        operators = []
        weights = []
        
        for operator, competency in operators_with_competencies:
            operators.append(operator)
            weights.append(competency.weight)
        
        # Вычисляем общую сумму весов
        total_weight = sum(weights)
        
        if total_weight <= 0:
            return None
        
        # Нормализуем веса в вероятности
        probabilities = [w / total_weight for w in weights]
        
        # Выбираем оператора случайным образом с учетом вероятностей
        selected_operator = random.choices(operators, weights=probabilities, k=1)[0]
        
        return selected_operator
    
    def distribute_contact(self, request: ContactDistributionRequest) -> Tuple[Contact, Client, Optional[Operator], str, bool]:
        # 1. Находим или создаем клиента
        client_service = ClientService(self.db)
        client, is_new_client = client_service.get_or_create_client(
            request.client_external_id, request.client_name
        )
        
        # 2. Создаем обращение
        contact_service = ContactService(self.db)
        contact = contact_service.create_contact(
            ContactCreate(
                client_external_id=request.client_external_id,
                source_id=request.source_id,
                message=request.message
            ),
            client.id
        )
        
        # 3. Проверяем, есть ли у клиента уже назначенный оператор
        assignment_service = ClientAssignmentService(self.db)
        existing_assignment = assignment_service.get_active_assignment(client.id)
        
        if existing_assignment:
            operator = self.db.query(Operator).filter(Operator.id == existing_assignment.operator_id).first()
            if operator and operator.is_active and operator.current_active_clients < operator.max_active_clients:
                # Назначаем обращение существующему оператору
                contact = contact_service.assign_contact_to_operator(contact.id, operator.id)
                
                # Обновляем время последнего контакта клиента
                client.last_contact_at = datetime.utcnow()
                self.db.commit()
                
                return contact, client, operator, f"Назначен существующему оператору {operator.name}", is_new_client
            else:
                # Оператор неактивен или превысил лимит - деактивируем назначение
                self.db.query(ClientAssignment).filter(
                    ClientAssignment.client_id == client.id,
                    ClientAssignment.is_active == True
                ).update({"is_active": False, "deactivated_at": datetime.utcnow()})
                self.db.commit()
        
        # 4. Находим доступных операторов для источника
        operators_with_competencies = (
            self.db.query(Operator, OperatorCompetency)
            .join(OperatorCompetency, Operator.id == OperatorCompetency.operator_id)
            .filter(
                Operator.is_active == True,
                Operator.current_active_clients < Operator.max_active_clients,
                OperatorCompetency.source_id == request.source_id
            )
            .all()
        )
        
        if not operators_with_competencies:
            # Нет доступных операторов - создаем обращение без оператора
            client.last_contact_at = datetime.utcnow()
            self.db.commit()
            return contact, client, None, "Нет доступных операторов для данного источника", is_new_client
        
        # 5. Выбираем оператора на основе весов (вероятностный подход)
        selected_operator = self._select_operator_by_weights(operators_with_competencies)
        
        if selected_operator:
            # Назначаем контакт оператору
            contact = contact_service.assign_contact_to_operator(contact.id, selected_operator.id)
            
            # Создаем назначение клиента оператору
            assignment_service.assign_client_to_operator(client.id, selected_operator.id)
            
            # Обновляем время последнего контакта
            client.last_contact_at = datetime.utcnow()
            self.db.commit()
            
            # Находим вес для сообщения
            competency_weight = next(
                (comp.weight for op, comp in operators_with_competencies if op.id == selected_operator.id),
                1.0
            )
            
            return contact, client, selected_operator, f"Распределен оператору {selected_operator.name} (вес: {competency_weight})", is_new_client
        
        # Если по какой-то причине не удалось выбрать оператора
        client.last_contact_at = datetime.utcnow()
        self.db.commit()
        return contact, client, None, "Не удалось выбрать оператора", is_new_client


class CompetencyService:
    def __init__(self, db: Session):
        self.db = db
    
    def set_competency(self, operator_id: int, source_id: int, weight: float):
        existing = (
            self.db.query(OperatorCompetency)
            .filter(
                OperatorCompetency.operator_id == operator_id,
                OperatorCompetency.source_id == source_id
            )
            .first()
        )
        
        if existing:
            existing.weight = weight
            self.db.commit()
            self.db.refresh(existing)
            return existing
        
        competency = OperatorCompetency(
            operator_id=operator_id,
            source_id=source_id,
            weight=weight
        )
        self.db.add(competency)
        self.db.commit()
        self.db.refresh(competency)
        return competency
    
    def get_operator_competencies(self, operator_id: int):
        return (
            self.db.query(OperatorCompetency)
            .filter(OperatorCompetency.operator_id == operator_id)
            .all()
        )
    
    def get_source_competencies(self, source_id: int):
        return (
            self.db.query(OperatorCompetency)
            .filter(OperatorCompetency.source_id == source_id)
            .all()
        )
    
    def set_source_distribution(self, config: SourceDistributionConfig):
        """Устанавливает веса для всех операторов источника"""
        # Удаляем существующие компетенции для источника
        self.db.query(OperatorCompetency).filter(
            OperatorCompetency.source_id == config.source_id
        ).delete()
        
        # Создаем новые компетенции
        competencies = []
        for operator_id, weight in config.operator_weights.items():
            competency = OperatorCompetency(
                operator_id=operator_id,
                source_id=config.source_id,
                weight=weight
            )
            self.db.add(competency)
            competencies.append(competency)
        
        self.db.commit()
        return competencies
    
    def get_source_with_operators(self, source_id: int):
        """Получает источник с операторами и их весами"""
        source = self.db.query(Source).filter(Source.id == source_id).first()
        if not source:
            return None
        
        competencies = (
            self.db.query(OperatorCompetency, Operator)
            .join(Operator, Operator.id == OperatorCompetency.operator_id)
            .filter(OperatorCompetency.source_id == source_id)
            .all()
        )
        
        operators_with_weights = []
        for comp, operator in competencies:
            operators_with_weights.append({
                "id": operator.id,
                "name": operator.name,
                "weight": comp.weight,
                "is_active": operator.is_active,
                "current_active_clients": operator.current_active_clients,
                "max_active_clients": operator.max_active_clients
            })
        
        return {
            "source": source,
            "operators": operators_with_weights
        }


class StatsService:
    def __init__(self, db: Session):
        self.db = db
    
    def get_system_stats(self, limit: int = 50):
        """Получает общую статистику системы"""
        
        # Базовые счетчики
        total_clients = self.db.query(Client).count()
        total_contacts = self.db.query(Contact).count()
        total_operators = self.db.query(Operator).count()
        active_operators = self.db.query(Operator).filter(Operator.is_active == True).count()
        
        # Статистика по операторам
        operator_stats = []
        operators = self.db.query(Operator).all()
        
        for operator in operators:
            # Количество активных клиентов
            active_clients = (
                self.db.query(ClientAssignment)
                .filter(
                    ClientAssignment.operator_id == operator.id,
                    ClientAssignment.is_active == True
                )
                .count()
            )
            
            # Всего обращений
            total_contacts = (
                self.db.query(Contact)
                .filter(Contact.operator_id == operator.id)
                .count()
            )
            
            # Обращения по источникам
            contacts_by_source = {}
            source_contacts = (
                self.db.query(Source.name, func.count(Contact.id))
                .join(Contact, Source.id == Contact.source_id)
                .filter(Contact.operator_id == operator.id)
                .group_by(Source.id, Source.name)
                .all()
            )
            
            for source_name, count in source_contacts:
                contacts_by_source[source_name] = count
            
            operator_stats.append(DistributionStats(
                operator_id=operator.id,
                operator_name=operator.name,
                active_clients=active_clients,
                total_contacts=total_contacts,
                contacts_by_source=contacts_by_source
            ))
        
        # Последние клиенты с их статистикой
        recent_clients_data = (
            self.db.query(Client)
            .order_by(desc(Client.last_contact_at))
            .limit(limit)
            .all()
        )
        
        recent_clients = []
        for client in recent_clients_data:
            # Всего обращений клиента
            total_contacts = self.db.query(Contact).filter(Contact.client_id == client.id).count()
            
            # Обращения по источникам
            contacts_by_source = {}
            source_contacts = (
                self.db.query(Source.name, func.count(Contact.id))
                .join(Contact, Source.id == Contact.source_id)
                .filter(Contact.client_id == client.id)
                .group_by(Source.id, Source.name)
                .all()
            )
            
            for source_name, count in source_contacts:
                contacts_by_source[source_name] = count
            
            # Текущий оператор
            assigned_operator = None
            active_assignment = (
                self.db.query(ClientAssignment, Operator)
                .join(Operator, Operator.id == ClientAssignment.operator_id)
                .filter(
                    ClientAssignment.client_id == client.id,
                    ClientAssignment.is_active == True
                )
                .first()
            )
            
            if active_assignment:
                assigned_operator = active_assignment.Operator.name
            
            recent_clients.append(ClientStats(
                client=client,
                total_contacts=total_contacts,
                contacts_by_source=contacts_by_source,
                assigned_operator=assigned_operator
            ))
        
        return SystemStats(
            total_clients=total_clients,
            total_contacts=total_contacts,
            total_operators=total_operators,
            active_operators=active_operators,
            distribution_by_operators=operator_stats,
            recent_clients=recent_clients
        )
    
    def get_client_with_contacts(self, client_id: int):
        """Получает клиента со всеми его обращениями"""
        client = self.db.query(Client).filter(Client.id == client_id).first()
        if not client:
            return None
        
        # Все обращения клиента с деталями
        contacts = (
            self.db.query(Contact, Source, Operator)
            .join(Source, Source.id == Contact.source_id)
            .join(Operator, Operator.id == Contact.operator_id, isouter=True)
            .filter(Contact.client_id == client_id)
            .order_by(desc(Contact.created_at))
            .all()
        )
        
        contact_details = []
        for contact, source, operator in contacts:
            contact_details.append({
                "id": contact.id,
                "message": contact.message,
                "status": contact.status,
                "created_at": contact.created_at,
                "assigned_at": contact.assigned_at,
                "source": {
                    "id": source.id,
                    "name": source.name
                },
                "operator": {
                    "id": operator.id,
                    "name": operator.name
                } if operator else None
            })
        
        # Текущий оператор
        assigned_operator = None
        active_assignment = (
            self.db.query(ClientAssignment, Operator)
            .join(Operator, Operator.id == ClientAssignment.operator_id)
            .filter(
                ClientAssignment.client_id == client_id,
                ClientAssignment.is_active == True
            )
            .first()
        )
        
        if active_assignment:
            assigned_operator = {
                "id": active_assignment.Operator.id,
                "name": active_assignment.Operator.name
            }
        
        return {
            "client": client,
            "contacts": contact_details,
            "assigned_operator": assigned_operator
        }
