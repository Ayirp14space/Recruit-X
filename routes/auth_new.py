
@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.get_json()
    user = User.query.filter_by(email=data['email']).first()
    
    if user and bcrypt.checkpw(data['password'].encode(), user.password):
        token = create_access_token(identity=user.id)
        return jsonify({'token': token}), 200
    
    return jsonify({'error': 'Invalid credentials'}), 401