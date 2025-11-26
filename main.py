from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import get_db, create_tables
from models import Operator, Source, Contact, Client, ClientAssignment, OperatorCompetency
from schemas import (
    OperatorCreate, OperatorUpdate, Operator as OperatorSchema,
    SourceCreate, Source as SourceSchema,
    ContactCreate, Contact as ContactSchema, ContactUpdate,
    ClientCreate, Client as ClientSchema,
    ContactDistributionRequest, ContactDistributionResponse,
    OperatorCompetencyCreate, OperatorCompetency as OperatorCompetencySchema,
    ClientAssignment as ClientAssignmentSchema,
    SourceDistributionConfig, SystemStats
)
from services import (
    OperatorService, SourceService, ContactService, ClientService,
    DistributionService, CompetencyService, ClientAssignmentService, StatsService
)
from typing import List

app = FastAPI(title="Lead Distribution Service", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Создаем таблицы при старте
@app.on_event("startup")
def startup_event():
    create_tables()


# Операторы
@app.post("/operators/", response_model=OperatorSchema)
def create_operator(operator: OperatorCreate, db: Session = Depends(get_db)):
    service = OperatorService(db)
    return service.create_operator(operator)


@app.get("/operators/", response_model=List[OperatorSchema])
def get_operators(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    service = OperatorService(db)
    return service.get_operators(skip=skip, limit=limit)


@app.get("/operators/{operator_id}", response_model=OperatorSchema)
def get_operator(operator_id: int, db: Session = Depends(get_db)):
    service = OperatorService(db)
    operator = service.get_operator(operator_id)
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    return operator


@app.put("/operators/{operator_id}", response_model=OperatorSchema)
def update_operator(operator_id: int, operator_update: OperatorUpdate, db: Session = Depends(get_db)):
    service = OperatorService(db)
    operator = service.update_operator(operator_id, operator_update)
    if not operator:
        raise HTTPException(status_code=404, detail="Operator not found")
    return operator


@app.delete("/operators/{operator_id}")
def delete_operator(operator_id: int, db: Session = Depends(get_db)):
    service = OperatorService(db)
    if not service.delete_operator(operator_id):
        raise HTTPException(status_code=404, detail="Operator not found")
    return {"message": "Operator deleted successfully"}


# Клиенты
@app.post("/clients/", response_model=ClientSchema)
def create_client(client: ClientCreate, db: Session = Depends(get_db)):
    service = ClientService(db)
    client_obj, _ = service.get_or_create_client(client.external_id, client.name)
    return client_obj


@app.get("/clients/", response_model=List[ClientSchema])
def get_clients(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    service = ClientService(db)
    return service.get_clients(skip=skip, limit=limit)


@app.get("/clients/{client_id}", response_model=ClientSchema)
def get_client(client_id: int, db: Session = Depends(get_db)):
    service = ClientService(db)
    client = service.get_client(client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return client


@app.get("/clients/by-external-id/{external_id}", response_model=ClientSchema)
def get_client_by_external_id(external_id: str, db: Session = Depends(get_db)):
    service = ClientService(db)
    client, _ = service.get_or_create_client(external_id)
    return client


@app.get("/clients/{client_id}/details")
def get_client_with_contacts(client_id: int, db: Session = Depends(get_db)):
    """Получает клиента со всеми его обращениями"""
    service = StatsService(db)
    result = service.get_client_with_contacts(client_id)
    if not result:
        raise HTTPException(status_code=404, detail="Client not found")
    return result


# Источники
@app.post("/sources/", response_model=SourceSchema)
def create_source(source: SourceCreate, db: Session = Depends(get_db)):
    service = SourceService(db)
    return service.create_source(source)


@app.get("/sources/", response_model=List[SourceSchema])
def get_sources(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    service = SourceService(db)
    return service.get_sources(skip=skip, limit=limit)


@app.get("/sources/{source_id}", response_model=SourceSchema)
def get_source(source_id: int, db: Session = Depends(get_db)):
    service = SourceService(db)
    source = service.get_source(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    return source


@app.get("/sources/{source_id}/operators")
def get_source_with_operators(source_id: int, db: Session = Depends(get_db)):
    """Получает источник с операторами и их весами"""
    service = CompetencyService(db)
    result = service.get_source_with_operators(source_id)
    if not result:
        raise HTTPException(status_code=404, detail="Source not found")
    return result


@app.post("/sources/{source_id}/distribution")
def set_source_distribution(source_id: int, config: SourceDistributionConfig, db: Session = Depends(get_db)):
    """Устанавливает веса распределения для источника"""
    if config.source_id != source_id:
        raise HTTPException(status_code=400, detail="Source ID mismatch")
    
    service = CompetencyService(db)
    
    # Проверяем существование источника
    source_service = SourceService(db)
    if not source_service.get_source(source_id):
        raise HTTPException(status_code=404, detail="Source not found")
    
    # Проверяем существование операторов
    operator_service = OperatorService(db)
    for operator_id in config.operator_weights.keys():
        if not operator_service.get_operator(operator_id):
            raise HTTPException(status_code=404, detail=f"Operator {operator_id} not found")
    
    competencies = service.set_source_distribution(config)
    return {"message": f"Set distribution for {len(competencies)} operators"}


# Обращения
@app.post("/contacts/", response_model=ContactSchema)
def create_contact(contact: ContactCreate, db: Session = Depends(get_db)):
    # Сначала находим или создаем клиента
    client_service = ClientService(db)
    client, _ = client_service.get_or_create_client(contact.client_external_id)
    
    # Создаем обращение
    service = ContactService(db)
    return service.create_contact(contact, client.id)


@app.get("/contacts/", response_model=List[ContactSchema])
def get_contacts(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    service = ContactService(db)
    return service.get_contacts(skip=skip, limit=limit)


@app.get("/contacts/{contact_id}", response_model=ContactSchema)
def get_contact(contact_id: int, db: Session = Depends(get_db)):
    service = ContactService(db)
    contact = service.get_contact(contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@app.put("/contacts/{contact_id}", response_model=ContactSchema)
def update_contact(contact_id: int, contact_update: ContactUpdate, db: Session = Depends(get_db)):
    service = ContactService(db)
    contact = service.get_contact(contact_id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    
    if contact_update.operator_id:
        contact = service.assign_contact_to_operator(contact_id, contact_update.operator_id)
        if not contact:
            raise HTTPException(status_code=400, detail="Cannot assign contact - operator not found")
    
    if contact_update.status:
        contact.status = contact_update.status
        db.commit()
        db.refresh(contact)
    
    return contact


@app.post("/contacts/{contact_id}/assign/{operator_id}", response_model=ContactSchema)
def assign_contact_to_operator(contact_id: int, operator_id: int, db: Session = Depends(get_db)):
    service = ContactService(db)
    contact = service.assign_contact_to_operator(contact_id, operator_id)
    if not contact:
        raise HTTPException(status_code=400, detail="Cannot assign contact - operator not found")
    return contact


# Распределение
@app.post("/distribute/", response_model=ContactDistributionResponse)
def distribute_contact(request: ContactDistributionRequest, db: Session = Depends(get_db)):
    service = DistributionService(db)
    
    # Проверяем существование источника
    source_service = SourceService(db)
    source = source_service.get_source(request.source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Source not found")
    
    contact, client, operator, reason, is_new_client = service.distribute_contact(request)
    
    operator_schema = OperatorSchema.from_orm(operator) if operator else None
    
    return ContactDistributionResponse(
        contact=ContactSchema.from_orm(contact),
        client=ClientSchema.from_orm(client),
        assigned_operator=operator_schema,
        distribution_reason=reason,
        is_new_client=is_new_client
    )


# Назначения клиентов
@app.get("/clients/{client_id}/assignments", response_model=List[ClientAssignmentSchema])
def get_client_assignments(client_id: int, db: Session = Depends(get_db)):
    assignments = (
        db.query(ClientAssignment)
        .filter(ClientAssignment.client_id == client_id)
        .all()
    )
    return [ClientAssignmentSchema.from_orm(a) for a in assignments]


@app.get("/operators/{operator_id}/assignments", response_model=List[ClientAssignmentSchema])
def get_operator_assignments(operator_id: int, db: Session = Depends(get_db)):
    assignments = (
        db.query(ClientAssignment)
        .filter(ClientAssignment.operator_id == operator_id)
        .all()
    )
    return [ClientAssignmentSchema.from_orm(a) for a in assignments]


# Компетенции
@app.post("/competencies/", response_model=OperatorCompetencySchema)
def set_competency(
    operator_id: int,
    source_id: int,
    weight: float,
    db: Session = Depends(get_db)
):
    service = CompetencyService(db)
    
    # Проверяем существование оператора и источника
    operator_service = OperatorService(db)
    source_service = SourceService(db)
    
    if not operator_service.get_operator(operator_id):
        raise HTTPException(status_code=404, detail="Operator not found")
    
    if not source_service.get_source(source_id):
        raise HTTPException(status_code=404, detail="Source not found")
    
    return service.set_competency(operator_id, source_id, weight)


@app.get("/operators/{operator_id}/competencies", response_model=List[OperatorCompetencySchema])
def get_operator_competencies(operator_id: int, db: Session = Depends(get_db)):
    service = CompetencyService(db)
    
    # Проверяем существование оператора
    operator_service = OperatorService(db)
    if not operator_service.get_operator(operator_id):
        raise HTTPException(status_code=404, detail="Operator not found")
    
    return service.get_operator_competencies(operator_id)


@app.get("/sources/{source_id}/competencies", response_model=List[OperatorCompetencySchema])
def get_source_competencies(source_id: int, db: Session = Depends(get_db)):
    service = CompetencyService(db)
    
    # Проверяем существование источника
    source_service = SourceService(db)
    if not source_service.get_source(source_id):
        raise HTTPException(status_code=404, detail="Source not found")
    
    return service.get_source_competencies(source_id)


# Статистика и состояние системы
@app.get("/stats/system", response_model=SystemStats)
def get_system_stats(limit: int = 50, db: Session = Depends(get_db)):
    """Получает общую статистику системы"""
    service = StatsService(db)
    return service.get_system_stats(limit=limit)


@app.get("/stats/clients")
def get_clients_stats(skip: int = 0, limit: int = 50, db: Session = Depends(get_db)):
    """Получает статистику по клиентам"""
    service = StatsService(db)
    system_stats = service.get_system_stats(limit=limit)
    return {
        "total": system_stats.total_clients,
        "clients": system_stats.recent_clients[skip:skip+limit]
    }


@app.get("/stats/operators")
def get_operators_stats(db: Session = Depends(get_db)):
    """Получает статистику по операторам"""
    service = StatsService(db)
    system_stats = service.get_system_stats()
    return {
        "total": system_stats.total_operators,
        "active": system_stats.active_operators,
        "operators": system_stats.distribution_by_operators
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
