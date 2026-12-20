import React from 'react';
import ReactDOM from 'react-dom/client';
import { Amplify } from 'aws-amplify';
import outputs from './amplify_outputs.json';
import App from './App';
import './style.css';

<<<<<<< HEAD
const auth = outputs.auth;
if (
  outputs.version !== '1' ||
  !auth?.aws_region ||
  !auth?.user_pool_id ||
  !auth?.user_pool_client_id
) {
  throw new Error(
    'WinterDrop Cognito configuration is incomplete. Run configure_frontend.py and rebuild the frontend.'
  );
}

=======
const auth = (outputs as any)?.auth;
if (!auth?.aws_region || !auth?.user_pool_id || !auth?.user_pool_client_id) {
  throw new Error('WinterDrop authentication is not configured. Run configure_frontend.py after deploying the AWS stack.');
}
>>>>>>> efcc4ac (debugged)
Amplify.configure(outputs);

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
<<<<<<< HEAD
  </React.StrictMode>
=======
  </React.StrictMode>,
>>>>>>> efcc4ac (debugged)
);
