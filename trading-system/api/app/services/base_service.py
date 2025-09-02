"""
Base service class for the MT5 Trading System.
Contains common database operations and patterns.
"""

from typing import Any, Dict, List, Optional, Type, TypeVar, Generic
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.exc import IntegrityError, NoResultFound
import logging
from datetime import datetime
import uuid

from app.core.database import Base
from app.core.exceptions import TradingSystemException

logger = logging.getLogger(__name__)

# Generic type for database models
ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType")
UpdateSchemaType = TypeVar("UpdateSchemaType")


class DatabaseError(TradingSystemException):
    """Database operation error."""
    pass


class NotFoundError(TradingSystemException):
    """Resource not found error."""
    pass


class DuplicateError(TradingSystemException):
    """Duplicate resource error."""
    pass


class BaseService(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    """
    Base service class with common CRUD operations.
    Provides standard database operations for all models.
    """

    def __init__(self, model: Type[ModelType]):
        """
        Initialize the service with a model class.
        
        Args:
            model: SQLAlchemy model class
        """
        self.model = model

    async def create(
        self,
        session: AsyncSession,
        obj_in: CreateSchemaType,
        **kwargs
    ) -> ModelType:
        """
        Create a new record in the database.
        
        Args:
            session: Database session
            obj_in: Pydantic schema with creation data
            **kwargs: Additional fields to set
            
        Returns:
            Created model instance
            
        Raises:
            DuplicateError: If record already exists
            DatabaseError: If database operation fails
        """
        try:
            # Convert Pydantic model to dict
            obj_data = obj_in.dict() if hasattr(obj_in, 'dict') else obj_in
            obj_data.update(kwargs)
            
            # Create model instance
            db_obj = self.model(**obj_data)
            session.add(db_obj)
            await session.flush()
            
            # Simple refresh without relationship loading to avoid SQLAlchemy conflicts
            await session.refresh(db_obj, attribute_names=[col.name for col in self.model.__table__.columns])
            
            logger.info(f"Created {self.model.__name__} with ID: {db_obj.id}")
            return db_obj
            
        except IntegrityError as e:
            await session.rollback()
            logger.error(f"Integrity error creating {self.model.__name__}: {e}")
            raise DuplicateError(f"Record already exists: {str(e)}")
        except Exception as e:
            await session.rollback()
            logger.error(f"Error creating {self.model.__name__}: {e}")
            raise DatabaseError(f"Failed to create record: {str(e)}")

    async def get(
        self,
        session: AsyncSession,
        id: uuid.UUID,
        load_relationships: Optional[List[str]] = None
    ) -> Optional[ModelType]:
        """
        Get a record by ID.
        
        Args:
            session: Database session
            id: Record UUID
            load_relationships: List of relationships to eager load
            
        Returns:
            Model instance or None if not found
        """
        try:
            query = select(self.model).where(self.model.id == id)
            
            # Add eager loading for relationships
            if load_relationships:
                for relationship in load_relationships:
                    query = query.options(selectinload(getattr(self.model, relationship)))
            
            result = await session.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting {self.model.__name__} by ID {id}: {e}")
            raise DatabaseError(f"Failed to get record: {str(e)}")

    async def get_by_field(
        self,
        session: AsyncSession,
        field_name: str,
        field_value: Any,
        load_relationships: Optional[List[str]] = None
    ) -> Optional[ModelType]:
        """
        Get a record by a specific field.
        
        Args:
            session: Database session
            field_name: Name of the field to search by
            field_value: Value to search for
            load_relationships: List of relationships to eager load
            
        Returns:
            Model instance or None if not found
        """
        try:
            field = getattr(self.model, field_name)
            query = select(self.model).where(field == field_value)
            
            # Add eager loading for relationships
            if load_relationships:
                for relationship in load_relationships:
                    query = query.options(selectinload(getattr(self.model, relationship)))
            
            result = await session.execute(query)
            return result.scalar_one_or_none()
            
        except Exception as e:
            logger.error(f"Error getting {self.model.__name__} by {field_name}={field_value}: {e}")
            raise DatabaseError(f"Failed to get record: {str(e)}")

    async def get_multi(
        self,
        session: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        filters: Optional[Dict[str, Any]] = None,
        order_by: Optional[str] = None,
        order_desc: bool = True,
        load_relationships: Optional[List[str]] = None
    ) -> List[ModelType]:
        """
        Get multiple records with filtering and pagination.
        
        Args:
            session: Database session
            skip: Number of records to skip
            limit: Maximum number of records to return
            filters: Dictionary of field filters
            order_by: Field name to order by
            order_desc: Whether to order in descending order
            load_relationships: List of relationships to eager load
            
        Returns:
            List of model instances
        """
        try:
            query = select(self.model)
            
            # Apply filters
            if filters:
                for field_name, field_value in filters.items():
                    if field_value is not None:
                        field = getattr(self.model, field_name)
                        if isinstance(field_value, list):
                            query = query.where(field.in_(field_value))
                        else:
                            query = query.where(field == field_value)
            
            # Apply ordering
            if order_by:
                order_field = getattr(self.model, order_by)
                if order_desc:
                    query = query.order_by(order_field.desc())
                else:
                    query = query.order_by(order_field.asc())
            
            # Add eager loading for relationships
            if load_relationships:
                for relationship in load_relationships:
                    query = query.options(selectinload(getattr(self.model, relationship)))
            
            # Apply pagination
            query = query.offset(skip).limit(limit)
            
            result = await session.execute(query)
            return result.scalars().all()
            
        except Exception as e:
            logger.error(f"Error getting multiple {self.model.__name__} records: {e}")
            raise DatabaseError(f"Failed to get records: {str(e)}")

    async def count(
        self,
        session: AsyncSession,
        filters: Optional[Dict[str, Any]] = None
    ) -> int:
        """
        Count records with optional filtering.
        
        Args:
            session: Database session
            filters: Dictionary of field filters
            
        Returns:
            Number of matching records
        """
        try:
            query = select(func.count(self.model.id))
            
            # Apply filters
            if filters:
                for field_name, field_value in filters.items():
                    if field_value is not None:
                        field = getattr(self.model, field_name)
                        if isinstance(field_value, list):
                            query = query.where(field.in_(field_value))
                        else:
                            query = query.where(field == field_value)
            
            result = await session.execute(query)
            return result.scalar() or 0
            
        except Exception as e:
            logger.error(f"Error counting {self.model.__name__} records: {e}")
            raise DatabaseError(f"Failed to count records: {str(e)}")

    async def update(
        self,
        session: AsyncSession,
        id: uuid.UUID,
        obj_in: UpdateSchemaType,
        **kwargs
    ) -> Optional[ModelType]:
        """
        Update a record by ID.
        
        Args:
            session: Database session
            id: Record UUID
            obj_in: Pydantic schema with update data
            **kwargs: Additional fields to update
            
        Returns:
            Updated model instance or None if not found
            
        Raises:
            NotFoundError: If record not found
            DatabaseError: If database operation fails
        """
        try:
            # Get existing record
            db_obj = await self.get(session, id)
            if not db_obj:
                raise NotFoundError(f"{self.model.__name__} with ID {id} not found")
            
            # Convert Pydantic model to dict, excluding unset fields
            if hasattr(obj_in, 'dict'):
                update_data = obj_in.dict(exclude_unset=True)
            else:
                update_data = obj_in
            
            update_data.update(kwargs)
            
            # Update fields
            for field, value in update_data.items():
                if hasattr(db_obj, field):
                    setattr(db_obj, field, value)
            
            # Set updated timestamp if model has it
            if hasattr(db_obj, 'updated_at'):
                db_obj.updated_at = datetime.utcnow()
            
            await session.flush()
            await session.refresh(db_obj)
            
            logger.info(f"Updated {self.model.__name__} with ID: {id}")
            return db_obj
            
        except NotFoundError:
            raise
        except Exception as e:
            await session.rollback()
            logger.error(f"Error updating {self.model.__name__} with ID {id}: {e}")
            raise DatabaseError(f"Failed to update record: {str(e)}")

    async def delete(
        self,
        session: AsyncSession,
        id: uuid.UUID
    ) -> bool:
        """
        Delete a record by ID.
        
        Args:
            session: Database session
            id: Record UUID
            
        Returns:
            True if record was deleted, False if not found
            
        Raises:
            DatabaseError: If database operation fails
        """
        try:
            # Check if record exists
            db_obj = await self.get(session, id)
            if not db_obj:
                return False
            
            await session.delete(db_obj)
            await session.flush()
            
            logger.info(f"Deleted {self.model.__name__} with ID: {id}")
            return True
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Error deleting {self.model.__name__} with ID {id}: {e}")
            raise DatabaseError(f"Failed to delete record: {str(e)}")

    async def bulk_create(
        self,
        session: AsyncSession,
        objects: List[CreateSchemaType]
    ) -> List[ModelType]:
        """
        Create multiple records in bulk.
        
        Args:
            session: Database session
            objects: List of Pydantic schemas with creation data
            
        Returns:
            List of created model instances
            
        Raises:
            DatabaseError: If database operation fails
        """
        try:
            db_objects = []
            for obj_in in objects:
                obj_data = obj_in.dict() if hasattr(obj_in, 'dict') else obj_in
                db_obj = self.model(**obj_data)
                db_objects.append(db_obj)
            
            session.add_all(db_objects)
            await session.flush()
            
            # Refresh all objects to get IDs
            for db_obj in db_objects:
                await session.refresh(db_obj)
            
            logger.info(f"Bulk created {len(db_objects)} {self.model.__name__} records")
            return db_objects
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Error bulk creating {self.model.__name__} records: {e}")
            raise DatabaseError(f"Failed to bulk create records: {str(e)}")

    async def exists(
        self,
        session: AsyncSession,
        id: uuid.UUID
    ) -> bool:
        """
        Check if a record exists by ID.
        
        Args:
            session: Database session
            id: Record UUID
            
        Returns:
            True if record exists, False otherwise
        """
        try:
            query = select(func.count(self.model.id)).where(self.model.id == id)
            result = await session.execute(query)
            count = result.scalar() or 0
            return count > 0
            
        except Exception as e:
            logger.error(f"Error checking existence of {self.model.__name__} with ID {id}: {e}")
            raise DatabaseError(f"Failed to check record existence: {str(e)}")

    async def get_or_create(
        self,
        session: AsyncSession,
        defaults: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> tuple[ModelType, bool]:
        """
        Get an existing record or create a new one.
        
        Args:
            session: Database session
            defaults: Default values for creation
            **kwargs: Fields to search by
            
        Returns:
            Tuple of (model_instance, created_flag)
        """
        try:
            # Try to get existing record
            query = select(self.model)
            for field_name, field_value in kwargs.items():
                field = getattr(self.model, field_name)
                query = query.where(field == field_value)
            
            result = await session.execute(query)
            existing = result.scalar_one_or_none()
            
            if existing:
                return existing, False
            
            # Create new record
            create_data = kwargs.copy()
            if defaults:
                create_data.update(defaults)
            
            db_obj = self.model(**create_data)
            session.add(db_obj)
            await session.flush()
            await session.refresh(db_obj)
            
            logger.info(f"Created new {self.model.__name__} with get_or_create")
            return db_obj, True
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Error in get_or_create for {self.model.__name__}: {e}")
            raise DatabaseError(f"Failed to get or create record: {str(e)}")
