from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


class OperatorBase(BaseModel):
    name: str
    max_active_clients: int = 10
    is_active: bool = True


class OperatorCreate(OperatorBase):
    pass


class OperatorUpdate(BaseModel):
    name: Optional[str] = None
    max_active_clients: Optional[int] = None
    is_active: Optional[bool] = None


class Operator(OperatorBase):
    id: int
    current_active_clients: int = 0
    created_at: datetime
    
    class Config:
        from_attributes = True


class ClientBase(BaseModel):
    external_id: str
    name: Optional[str] = None


class ClientCreate(ClientBase):
    pass


class Client(ClientBase):
    id: int
    first_contact_at: datetime
    last_contact_at: datetime
    
    class Config:
        from_attributes = True


class SourceBase(BaseModel):
    name: str
    description: Optional[str] = None


class SourceCreate(SourceBase):
    pass


class Source(SourceBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class OperatorCompetencyBase(BaseModel):
    operator_id: int
    source_id: int
    weight: float = 1.0


class OperatorCompetencyCreate(OperatorCompetencyBase):
    pass


class OperatorCompetency(OperatorCompetencyBase):
    id: int
    
    class Config:
        from_attributes = True


class ContactBase(BaseModel):
    client_external_id: str  # внешний ID клиента для поиска/создания
    source_id: int
    message: Optional[str] = None


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    status: Optional[str] = None
    operator_id: Optional[int] = None


class Contact(ContactBase):
    id: int
    client_id: int
    operator_id: Optional[int] = None
    status: str
    created_at: datetime
    assigned_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ClientAssignmentBase(BaseModel):
    client_id: int
    operator_id: int


class ClientAssignment(ClientAssignmentBase):
    id: int
    is_active: bool
    assigned_at: datetime
    deactivated_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class ContactDistributionRequest(BaseModel):
    client_external_id: str  # телефон, email или другой идентификатор клиента
    source_id: int
    message: Optional[str] = None
    client_name: Optional[str] = None  # имя клиента если известно


class ContactDistributionResponse(BaseModel):
    contact: Contact
    client: Client
    assigned_operator: Optional[Operator] = None
    distribution_reason: str
    is_new_client: bool


class SourceDistributionConfig(BaseModel):
    source_id: int
    operator_weights: Dict[int, float]  # operator_id -> weight


class DistributionStats(BaseModel):
    operator_id: int
    operator_name: str
    active_clients: int
    total_contacts: int
    contacts_by_source: Dict[str, int]  # source_name -> count


class ClientStats(BaseModel):
    client: Client
    total_contacts: int
    contacts_by_source: Dict[str, int]
    assigned_operator: Optional[str] = None


class SystemStats(BaseModel):
    total_clients: int
    total_contacts: int
    total_operators: int
    active_operators: int
    distribution_by_operators: List[DistributionStats]
    recent_clients: List[ClientStats]
