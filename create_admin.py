from app import create_app, db
from app.models import User
import sys

def create_admin():
    app = create_app('development')
    
    with app.app_context():
        db.create_all()
        
        username = input('Enter admin username: ')
        phone = input('Enter admin phone: ')
        password = input('Enter admin password: ')
        
        if User.query.filter_by(username=username).first():
            print(f'User {username} already exists')
            sys.exit(1)
        
        admin = User(
            username=username,
            phone=phone,
            is_admin=True,
            credit_score=100
        )
        admin.set_password(password)
        
        db.session.add(admin)
        db.session.commit()
        
        print(f'Admin user {username} created successfully')

if __name__ == '__main__':
    create_admin()
