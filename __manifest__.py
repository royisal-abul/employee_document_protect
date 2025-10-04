{
    'name': "Employee Document Protect",
    'version': '1.0',
    'author': "Custom Dev",
    'category': 'Human Resources',
    'summary': "Protect payslip PDFs with password and save in Documents",
    'depends': ['hr_payroll', 'documents'],
    'data': [
        'views/payroll_view.xml'
    ],
    'installable': True,
    'application': False,
}