from flask import Blueprint, request, jsonify
from services.mcq_evaluator import MCQEvaluator
from services.mistral_service import MistralService
from utils.storage import JSONStorage
from config import Config
import json
import os
import random

mcq_bp = Blueprint('mcq', __name__, url_prefix='/api/mcq')

# Load MCQ questions from JSON file (Fallback)
def load_questions():
    questions_file = 'data/questions_mcq.json'
    if os.path.exists(questions_file):
        with open(questions_file, 'r') as f:
            return json.load(f)
    return []

@mcq_bp.route('/questions', methods=['GET'])
def get_questions():
    """Get MCQ questions based on user profile (Dynamic)"""
    username = request.args.get('username')
    count = int(request.args.get('count', 10))
    
    # If no username, use fallback static questions (or error out)
    if not username:
        # Fallback to existing logic for backward capability
        all_questions = load_questions()
        selected = random.sample(all_questions, min(len(all_questions), count)) if all_questions else []
    else:
        # Dynamic Generation
        user = JSONStorage.get_user(username, Config.USERS_FILE)
        if not user:
             return jsonify({'error': 'User not found'}), 404
             
        mistral = MistralService()
        selected = mistral.generate_mcq_questions({
            'target_role': user.get('target_role'),
            'skills': user.get('skills'),
            'experience_level': user.get('experience_level')
        }, count=count)
        
        # Save generated questions to user session for validation later
        user['active_mcq_session'] = selected
        JSONStorage.save_user(username, user, Config.USERS_FILE)
    
    # Remove correct answers before sending
    questions_for_user = []
    for q in selected:
        q_copy = q.copy()
        questions_for_user.append({
            'id': q_copy.get('id'),
            'question': q_copy.get('question'),
            'options': q_copy.get('options'),
            'category': q_copy.get('category', 'General'),
            'difficulty': q_copy.get('difficulty', 'Medium')
        })
    
    return jsonify({
        'questions': questions_for_user,
        'total': len(selected)
    }), 200

@mcq_bp.route('/evaluate', methods=['POST'])
def evaluate_answers():
    """Evaluate MCQ answers against stored session"""
    data = request.json
    username = data.get('username')
    user_answers = data.get('answers', {})  # {question_id: answer}
    
    target_questions = []
    
    if username:
        user = JSONStorage.get_user(username, Config.USERS_FILE)
        if user and 'active_mcq_session' in user:
            target_questions = user['active_mcq_session']
    
    # Fallback to static loading if no session found (backward compat)
    if not target_questions:
        target_questions = load_questions()
    
    # Filter to only the questions relevant to this submission
    # (In dynamic case, target_questions IS the set, but good to be safe)
    # Actually for evaluation we need to find the question obj for each answer key
    session_questions_map = {q['id']: q for q in target_questions}
    
    relevant_questions = []
    for qid in user_answers.keys():
        if qid in session_questions_map:
            relevant_questions.append(session_questions_map[qid])
    
    # Evaluate
    result = MCQEvaluator.evaluate_mcq_set(relevant_questions, user_answers)
    
    # Get performance analysis
    analysis = MCQEvaluator.get_performance_analysis(result)
    
    # Optionally Save Score to User Profile
    if username:
        user = JSONStorage.get_user(username, Config.USERS_FILE)
        if user:
            user['mcq_score'] = result['score_percentage']
            JSONStorage.save_user(username, user, Config.USERS_FILE)
            
    return jsonify({
        'evaluation': result,
        'analysis': analysis
    }), 200
