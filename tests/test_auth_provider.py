import pytest
from sqlmodel import Session, select

from app.schemas.user import User
from app.schemas.users_auth_providers import UserAuthProvider
from app.services.auth_services import create_user, authenticate_user


@pytest.fixture(name="session")
def session_fixture():
    # Use real PostgreSQL engine but wrap the entire test in a transaction that rolls back
    from app.db.session import engine
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    
    yield session
    
    session.close()
    transaction.rollback()
    connection.close()


def test_create_user_creates_auth_provider(session: Session):
    # Given
    email = "testuser@example.com"
    password = "securePassword123"
    full_name = "Test User"

    # Clean up any existing test user if present (though transaction rollback handles it)
    existing_user = session.exec(select(User).where(User.email == email)).first()
    if existing_user:
        session.delete(existing_user)
        session.commit()

    # When
    user = create_user(session, email, password, full_name)

    # Then: User was created successfully
    assert user.id is not None
    assert user.email == email
    assert user.full_name == full_name

    # Then: Corresponding UserAuthProvider was created
    statement = select(UserAuthProvider).where(UserAuthProvider.user_id == user.id)
    auth_provider = session.exec(statement).first()
    
    assert auth_provider is not None
    assert auth_provider.provider == "email"
    assert auth_provider.provider_user_id == str(user.id)
    assert auth_provider.user_id == user.id

    # Then: Relationship back-populates correctly
    assert auth_provider.user == user
    assert user.auth_providers == [auth_provider]


def test_authenticate_user_lazily_creates_auth_provider(session: Session):
    # Given: A user created without an auth provider
    email = "legacyuser@example.com"
    password = "securePassword123"
    
    existing_user = session.exec(select(User).where(User.email == email)).first()
    if existing_user:
        session.delete(existing_user)
        session.commit()

    # We will manually construct and insert a User to skip create_user's hook
    from app.services.auth_services import create_password_hash
    hashed_password = create_password_hash(password)
    user = User(
        email=email,
        hashed_password=hashed_password,
        full_name="Legacy User",
        is_active=True,
        is_verified=False
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    # Verify no auth provider exists yet
    statement = select(UserAuthProvider).where(UserAuthProvider.user_id == user.id)
    # Delete if it existed due to a previous aborted test
    existing_providers = session.exec(statement).all()
    for provider in existing_providers:
        session.delete(provider)
    session.commit()
    
    assert session.exec(statement).first() is None

    # When: We authenticate the user
    authenticated_user = authenticate_user(session, email, password)

    # Then: User is authenticated successfully
    assert authenticated_user is not None
    assert authenticated_user.id == user.id

    # Then: UserAuthProvider is lazily created
    auth_provider = session.exec(statement).first()
    assert auth_provider is not None
    assert auth_provider.provider == "email"
    assert auth_provider.provider_user_id == str(user.id)
    assert auth_provider.user == authenticated_user
